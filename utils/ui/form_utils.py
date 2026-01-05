"""
表单工具 - 专门处理表单相关操作
"""
import time
from typing import Dict, List, Optional, Tuple, Any, Union
from playwright.sync_api import Page, Locator, ElementHandle

from utils.element.element_finder import ElementFinder
from utils.logger import get_logger
from config.element_config import element_config

logger = get_logger("FormUtils")


class FormUtils:
    """表单工具 - 专门处理表单相关操作"""

    def __init__(self, page: Page, finder: ElementFinder):
        """
        初始化表单工具

        Args:
            page: Playwright页面对象
            finder: 元素查找器
        """
        self.page = page
        self.finder = finder

    def fill_form_by_labels(self, form_data: Dict[str, Any],
                            container: Locator = None) -> Dict[str, Any]:
        """
        根据标签填充表单

        Args:
            form_data: 表单数据字典 {标签: 值}
            container: 表单容器，None表示整个页面

        Returns:
            实际填充的数据字典
        """
        if container is None:
            container = self.page

        filled_data = {}

        for label, value in form_data.items():
            try:
                # 查找表单字段
                field = self.find_field_by_label(label, container)
                if not field:
                    logger.warning(f"未找到字段: {label}")
                    continue

                # 填充字段
                success, actual_value = self.fill_field(field, value)
                if success:
                    filled_data[label] = actual_value
                    logger.debug(f"填充字段: {label} = {actual_value}")

            except Exception as e:
                logger.error(f"填充字段 {label} 异常: {e}")
                continue

        logger.info(f"成功填充 {len(filled_data)}/{len(form_data)} 个字段")
        return filled_data

    def find_field_by_label(self, label: str,
                            container: Locator = None) -> Optional[Locator]:
        """
        根据标签查找表单字段

        Args:
            label: 字段标签
            container: 查找容器

        Returns:
            找到的字段元素或None
        """
        if container is None:
            container = self.page

        try:
            # 方法1: 通过Element UI的表单项查找
            form_items = container.locator(".el-form-item").all()
            for item in form_items:
                if not item.is_visible():
                    continue

                # 获取标签文本
                label_el = item.locator(".el-form-item__label").first
                if label_el.count() > 0:
                    label_text = label_el.inner_text().strip().rstrip(":：*")
                    if label_text == label or label in label_text:
                        # 返回表单项的内容区域
                        content = item.locator(".el-form-item__content").first
                        if content.count() > 0:
                            return content

            # 方法2: 通过label标签的for属性查找
            try:
                label_elements = container.locator(f"label:has-text('{label}')").all()
                for label_el in label_elements:
                    if label_el.is_visible():
                        # 获取for属性
                        for_attr = label_el.get_attribute("for")
                        if for_attr:
                            # 通过id查找对应的输入框
                            input_el = container.locator(f"#{for_attr}").first
                            if input_el.count() > 0:
                                return input_el

                        # 如果没有for属性，找相邻的输入框
                        input_el = label_el.locator("+ input, + select, + textarea").first
                        if input_el.count() > 0:
                            return input_el
            except:
                pass

            # 方法3: 通过placeholder查找
            try:
                input_els = container.locator(f"input[placeholder*='{label}'], textarea[placeholder*='{label}']").all()
                for input_el in input_els:
                    if input_el.is_visible():
                        return input_el
            except:
                pass

            # 方法4: 通过相邻文本查找
            try:
                # 查找包含标签文本的元素
                text_elements = container.locator(f":has-text('{label}')").all()
                for text_el in text_elements:
                    if text_el.is_visible():
                        # 找相邻的输入元素
                        input_el = text_el.locator("+ input, + select, + textarea").first
                        if input_el.count() > 0:
                            return input_el

                        # 找后续的输入元素
                        input_el = text_el.locator("~ input, ~ select, ~ textarea").first
                        if input_el.count() > 0:
                            return input_el
            except:
                pass

            return None

        except Exception as e:
            logger.error(f"查找字段 {label} 异常: {e}")
            return None

    def fill_field(self, field: Locator, value: Any) -> Tuple[bool, Any]:
        """
        填充单个字段

        Args:
            field: 字段元素
            value: 要填充的值

        Returns:
            (是否成功, 实际填充的值)
        """
        try:
            # 检查字段类型
            field_type = self._detect_field_type(field)

            if field_type == "select":
                actual_value = self._fill_select(field, value)
            elif field_type == "date":
                actual_value = self._fill_date(field, value)
            elif field_type == "radio":
                actual_value = self._fill_radio(field, value)
            elif field_type == "checkbox":
                actual_value = self._fill_checkbox(field, value)
            elif field_type == "switch":
                actual_value = self._fill_switch(field, value)
            elif field_type == "cascader":
                actual_value = self._fill_cascader(field, value)
            elif field_type == "input_number":
                actual_value = self._fill_input_number(field, value)
            elif field_type == "textarea":
                actual_value = self._fill_textarea(field, value)
            else:
                actual_value = self._fill_input(field, value)

            if actual_value is not None:
                return True, actual_value
            else:
                return False, None

        except Exception as e:
            logger.error(f"填充字段异常: {e}")
            return False, None

    def _detect_field_type(self, field: Locator) -> str:
        """检测字段类型"""
        try:
            # 检查是否是下拉框
            if field.locator(".el-select").count() > 0:
                return "select"

            # 检查是否是日期选择器
            if field.locator(".el-date-editor").count() > 0:
                return "date"

            # 检查是否是单选框组
            if field.locator(".el-radio-group, .el-radio-button-group").count() > 0:
                return "radio"

            # 检查是否是复选框组
            if field.locator(".el-checkbox-group, .el-checkbox-button-group").count() > 0:
                return "checkbox"

            # 检查是否是Switch开关
            if field.locator(".el-switch").count() > 0:
                return "switch"

            # 检查是否是级联选择器
            if field.locator(".el-cascader").count() > 0:
                return "cascader"

            # 检查是否是数字输入框
            if field.locator(".el-input-number").count() > 0:
                return "input_number"

            # 检查是否是文本域
            if field.locator("textarea").count() > 0:
                return "textarea"

            # 默认是输入框
            return "input"

        except Exception as e:
            logger.debug(f"检测字段类型失败: {e}")
            return "input"

    def _fill_select(self, field: Locator, value: Any) -> Optional[str]:
        """填充下拉框"""
        try:
            select_el = field.locator(".el-select").first
            if not select_el.is_visible():
                return None

            # 检查是否禁用
            select_class = select_el.get_attribute("class") or ""
            if "is-disabled" in select_class:
                return None

            # 获取当前值
            current_input = select_el.locator("input").first
            current_value = ""
            if current_input.count() > 0:
                current_value = current_input.input_value()

            # 如果当前值已经是目标值，直接返回
            if current_value and str(value) in current_value:
                return current_value

            # 点击下拉框
            select_el.click()
            time.sleep(0.1)

            # 查找下拉菜单
            dropdown = self.page.locator(".el-select-dropdown:visible").last
            if dropdown.count() == 0:
                return None

            # 查找选项
            options = dropdown.locator(".el-select-dropdown__item").all()

            # 尝试匹配值
            value_str = str(value).lower()
            for option in options:
                if not option.is_visible():
                    continue

                option_text = option.inner_text().strip().lower()
                option_class = option.get_attribute("class") or ""

                if "is-disabled" not in option_class and value_str in option_text:
                    option.click()
                    time.sleep(0.05)
                    return option_text

            # 如果没有匹配，选择第一个可用的选项
            for option in options:
                if option.is_visible():
                    option_class = option.get_attribute("class") or ""
                    if "is-disabled" not in option_class:
                        option_text = option.inner_text().strip()
                        option.click()
                        time.sleep(0.05)
                        return option_text

            return None

        except Exception as e:
            logger.debug(f"填充下拉框失败: {e}")
            return None

    def _fill_date(self, field: Locator, value: Any) -> Optional[str]:
        """填充日期字段"""
        try:
            date_el = field.locator(".el-date-editor").first
            if not date_el.is_visible():
                return None

            date_input = date_el.locator("input").first
            if not date_input.is_visible():
                return None

            # 检查是否禁用
            disabled = date_input.get_attribute("disabled")
            if disabled is not None:
                return None

            # 格式化日期值
            if isinstance(value, str):
                date_str = value
            else:
                # 尝试转换为字符串
                date_str = str(value)

            # 清空并填充
            date_input.fill("")
            date_input.fill(date_str)
            date_input.press("Enter")
            time.sleep(0.05)

            return date_str

        except Exception as e:
            logger.debug(f"填充日期字段失败: {e}")
            return None

    def _fill_radio(self, field: Locator, value: Any) -> Optional[str]:
        """填充单选框"""
        try:
            radio_group = field.locator(".el-radio-group, .el-radio-button-group").first
            if not radio_group.is_visible():
                return None

            # 获取所有单选框
            radios = radio_group.locator(".el-radio, .el-radio-button").all()
            if not radios:
                return None

            value_str = str(value).lower()

            # 检查是否已经有选中的
            for radio in radios:
                radio_class = radio.get_attribute("class") or ""
                if "is-checked" in radio_class:
                    # 已经选中，检查是否需要改变
                    radio_text_el = radio.locator(".el-radio__label, .el-radio-button__inner").first
                    current_text = radio_text_el.inner_text().strip().lower() if radio_text_el.count() > 0 else ""
                    if value_str in current_text:
                        return current_text

            # 尝试匹配值
            for radio in radios:
                if not radio.is_visible():
                    continue

                radio_class = radio.get_attribute("class") or ""
                if "is-disabled" in radio_class:
                    continue

                # 获取单选框文本
                radio_text_el = radio.locator(".el-radio__label, .el-radio-button__inner").first
                if radio_text_el.count() > 0:
                    radio_text = radio_text_el.inner_text().strip().lower()
                    if value_str in radio_text:
                        radio.click()
                        time.sleep(0.05)
                        return radio_text

            # 选择第一个可用的单选框
            for radio in radios:
                if radio.is_visible():
                    radio_class = radio.get_attribute("class") or ""
                    if "is-disabled" not in radio_class:
                        radio_text_el = radio.locator(".el-radio__label, .el-radio-button__inner").first
                        radio_text = radio_text_el.inner_text().strip() if radio_text_el.count() > 0 else ""
                        radio.click()
                        time.sleep(0.05)
                        return radio_text

            return None

        except Exception as e:
            logger.debug(f"填充单选框失败: {e}")
            return None

    def _fill_checkbox(self, field: Locator, value: Any) -> Optional[List[str]]:
        """填充复选框"""
        try:
            checkbox_group = field.locator(".el-checkbox-group, .el-checkbox-button-group").first
            if not checkbox_group.is_visible():
                return None

            # 获取所有复选框
            checkboxes = checkbox_group.locator(".el-checkbox, .el-checkbox-button").all()
            if not checkboxes:
                return None

            selected_values = []

            # 如果value是列表，选择多个
            if isinstance(value, list):
                values_to_select = [str(v).lower() for v in value]

                for checkbox in checkboxes:
                    if not checkbox.is_visible():
                        continue

                    checkbox_class = checkbox.get_attribute("class") or ""
                    if "is-disabled" in checkbox_class:
                        continue

                    # 获取复选框文本
                    checkbox_text_el = checkbox.locator(".el-checkbox__label, .el-checkbox-button__inner").first
                    if checkbox_text_el.count() > 0:
                        checkbox_text = checkbox_text_el.inner_text().strip().lower()

                        # 检查是否需要选中
                        should_check = any(val in checkbox_text for val in values_to_select)
                        is_checked = "is-checked" in checkbox_class

                        if should_check and not is_checked:
                            checkbox.click()
                            time.sleep(0.05)
                            selected_values.append(checkbox_text)
                        elif not should_check and is_checked:
                            # 取消选中不需要的
                            checkbox.click()
                            time.sleep(0.05)
            else:
                # 选择第一个可用的复选框
                value_str = str(value).lower()

                for checkbox in checkboxes:
                    if not checkbox.is_visible():
                        continue

                    checkbox_class = checkbox.get_attribute("class") or ""
                    if "is-disabled" in checkbox_class:
                        continue

                    checkbox_text_el = checkbox.locator(".el-checkbox__label, .el-checkbox-button__inner").first
                    if checkbox_text_el.count() > 0:
                        checkbox_text = checkbox_text_el.inner_text().strip().lower()

                        if value_str in checkbox_text:
                            is_checked = "is-checked" in checkbox_class
                            if not is_checked:
                                checkbox.click()
                                time.sleep(0.05)
                                selected_values.append(checkbox_text)
                                break

            return selected_values if selected_values else None

        except Exception as e:
            logger.debug(f"填充复选框失败: {e}")
            return None

    def _fill_switch(self, field: Locator, value: Any) -> Optional[bool]:
        """填充Switch开关"""
        try:
            switch_el = field.locator(".el-switch").first
            if not switch_el.is_visible():
                return None

            switch_class = switch_el.get_attribute("class") or ""
            if "is-disabled" in switch_class:
                return None

            # 获取当前状态
            is_checked = "is-checked" in switch_class

            # 根据value决定是否切换
            value_bool = bool(value)
            if value_bool != is_checked:
                switch_el.click()
                time.sleep(0.05)
                return value_bool
            else:
                return is_checked

        except Exception as e:
            logger.debug(f"填充Switch失败: {e}")
            return None

    def _fill_cascader(self, field: Locator, value: Any) -> Optional[List[str]]:
        """填充级联选择器"""
        try:
            cascader_el = field.locator(".el-cascader").first
            if not cascader_el.is_visible():
                return None

            cascader_class = cascader_el.get_attribute("class") or ""
            if "is-disabled" in cascader_class:
                return None

            # 点击级联选择器
            cascader_el.click()
            time.sleep(0.1)

            # 查找级联面板
            panel = self.page.locator(".el-cascader-panel:visible").first
            if panel.count() == 0:
                return None

            selected_values = []

            # 如果value是列表，选择多级
            if isinstance(value, list):
                for i, level_value in enumerate(value):
                    level_nodes = panel.locator(f".el-cascader-menu:nth-child({i + 1}) .el-cascader-node").all()

                    for node in level_nodes:
                        if not node.is_visible():
                            continue

                        node_class = node.get_attribute("class") or ""
                        if "is-disabled" in node_class:
                            continue

                        node_text = node.inner_text().strip().lower()
                        if str(level_value).lower() in node_text:
                            node.click()
                            selected_values.append(node_text)
                            time.sleep(0.1)
                            break
            else:
                # 选择第一级
                first_level_nodes = panel.locator(".el-cascader-menu:first-child .el-cascader-node").all()

                for node in first_level_nodes:
                    if node.is_visible():
                        node_class = node.get_attribute("class") or ""
                        if "is-disabled" not in node_class:
                            node_text = node.inner_text().strip()
                            node.click()
                            selected_values.append(node_text)
                            time.sleep(0.1)
                            break

            return selected_values if selected_values else None

        except Exception as e:
            logger.debug(f"填充级联选择器失败: {e}")
            return None

    def _fill_input_number(self, field: Locator, value: Any) -> Optional[str]:
        """填充数字输入框"""
        try:
            number_input = field.locator(".el-input-number input").first
            if not number_input.is_visible():
                return None

            # 检查是否禁用
            disabled = number_input.get_attribute("disabled")
            if disabled is not None:
                return None

            value_str = str(value)
            number_input.fill(value_str)
            number_input.press("Enter")
            time.sleep(0.05)

            return value_str

        except Exception as e:
            logger.debug(f"填充数字输入框失败: {e}")
            return None

    def _fill_textarea(self, field: Locator, value: Any) -> Optional[str]:
        """填充文本域"""
        try:
            textarea = field.locator("textarea").first
            if not textarea.is_visible():
                return None

            # 检查是否禁用
            disabled = textarea.get_attribute("disabled")
            if disabled is not None:
                return None

            value_str = str(value)
            textarea.fill(value_str)
            time.sleep(0.05)

            return value_str

        except Exception as e:
            logger.debug(f"填充文本域失败: {e}")
            return None

    def _fill_input(self, field: Locator, value: Any) -> Optional[str]:
        """填充普通输入框"""
        try:
            # 查找输入框
            input_el = None
            input_selectors = [
                "input:not([type='hidden'])",
                ".el-input__inner",
                "input[type='text']",
                "input[type='password']",
                "input[type='email']",
                "input[type='tel']",
                "input[type='number']",
            ]

            for selector in input_selectors:
                input_el = field.locator(selector).first
                if input_el.count() > 0 and input_el.is_visible():
                    break

            if not input_el or input_el.count() == 0:
                return None

            # 检查是否禁用
            disabled = input_el.get_attribute("disabled")
            if disabled is not None:
                return None

            value_str = str(value)
            input_el.fill(value_str)
            time.sleep(0.05)

            return value_str

        except Exception as e:
            logger.debug(f"填充输入框失败: {e}")
            return None

    def get_form_values(self, container: Locator = None) -> Dict[str, Any]:
        """
        获取表单所有值

        Args:
            container: 表单容器

        Returns:
            表单值字典
        """
        if container is None:
            container = self.page

        form_values = {}

        try:
            # 获取所有表单项
            form_items = container.locator(".el-form-item").all()

            for item in form_items:
                if not item.is_visible():
                    continue

                try:
                    # 获取标签
                    label_el = item.locator(".el-form-item__label").first
                    if label_el.count() > 0:
                        label_text = label_el.inner_text().strip().rstrip(":：*")

                        # 获取值
                        value = self._get_field_value(item)
                        if value is not None:
                            form_values[label_text] = value
                except Exception as e:
                    logger.debug(f"获取表单项值失败: {e}")
                    continue

        except Exception as e:
            logger.error(f"获取表单值异常: {e}")

        return form_values

    def _get_field_value(self, form_item: Locator) -> Any:
        """获取字段值"""
        try:
            # 检查字段类型
            field_type = self._detect_field_type(form_item)

            if field_type == "select":
                # 获取下拉框的值
                select_input = form_item.locator(".el-select input").first
                if select_input.count() > 0:
                    return select_input.input_value()

            elif field_type == "date":
                # 获取日期选择器的值
                date_input = form_item.locator(".el-date-editor input").first
                if date_input.count() > 0:
                    return date_input.input_value()

            elif field_type == "radio":
                # 获取选中的单选框
                checked_radio = form_item.locator(".el-radio.is-checked, .el-radio-button.is-active").first
                if checked_radio.count() > 0:
                    label_el = checked_radio.locator(".el-radio__label, .el-radio-button__inner").first
                    if label_el.count() > 0:
                        return label_el.inner_text().strip()

            elif field_type == "checkbox":
                # 获取选中的复选框
                checked_checkboxes = form_item.locator(".el-checkbox.is-checked, .el-checkbox-button.is-active")
                values = []
                for i in range(checked_checkboxes.count()):
                    checkbox = checked_checkboxes.nth(i)
                    label_el = checkbox.locator(".el-checkbox__label, .el-checkbox-button__inner").first
                    if label_el.count() > 0:
                        values.append(label_el.inner_text().strip())
                return values if values else None

            elif field_type == "switch":
                # 获取Switch状态
                switch_el = form_item.locator(".el-switch").first
                switch_class = switch_el.get_attribute("class") or ""
                return "is-checked" in switch_class

            else:
                # 获取输入框的值
                input_el = form_item.locator("input, textarea").first
                if input_el.count() > 0:
                    return input_el.input_value()

            return None

        except Exception as e:
            logger.debug(f"获取字段值失败: {e}")
            return None

    def clear_form(self, container: Locator = None):
        """
        清空表单

        Args:
            container: 表单容器
        """
        if container is None:
            container = self.page

        try:
            # 查找所有输入框并清空
            inputs = container.locator("input, textarea").all()
            for input_el in inputs:
                if input_el.is_visible():
                    try:
                        input_el.fill("")
                    except:
                        pass

            # 重置下拉框
            selects = container.locator(".el-select").all()
            for select in selects:
                if select.is_visible():
                    try:
                        # 点击清除按钮
                        clear_btn = select.locator(".el-select__caret").first
                        if clear_btn.count() > 0:
                            clear_btn.click()
                    except:
                        pass

            logger.info("表单已清空")

        except Exception as e:
            logger.error(f"清空表单异常: {e}")

    def submit_form(self, button_text: str = None,
                    container: Locator = None) -> bool:
        """
        提交表单

        Args:
            button_text: 提交按钮文本
            container: 表单容器

        Returns:
            是否提交成功
        """
        if container is None:
            container = self.page

        try:
            # 查找提交按钮
            submit_btn = None

            if button_text:
                # 根据文本查找
                submit_btn = self.finder.find_button(button_text)
            else:
                # 查找主按钮
                primary_btns = container.locator(".el-button--primary").all()
                for btn in primary_btns:
                    if btn.is_visible() and btn.is_enabled():
                        btn_text = btn.inner_text().strip()
                        if btn_text and "取消" not in btn_text and "关闭" not in btn_text:
                            submit_btn = btn
                            break

            if not submit_btn:
                logger.warning("未找到提交按钮")
                return False

            # 点击提交按钮
            submit_btn.click()
            time.sleep(0.5)

            # 检查提交结果
            success = self._check_submit_result()
            return success

        except Exception as e:
            logger.error(f"提交表单异常: {e}")
            return False

    def _check_submit_result(self) -> bool:
        """检查提交结果"""
        try:
            # 检查成功提示
            success_selectors = [
                ".el-notification--success",
                ".el-message--success",
                ".el-dialog:not(:visible)",  # 弹窗关闭
            ]

            for selector in success_selectors:
                if self.page.locator(selector).count() > 0:
                    return True

            # 检查错误提示
            error_selectors = [
                ".el-notification--error",
                ".el-message--error",
                ".el-form-item__error",
            ]

            for selector in error_selectors:
                elements = self.page.locator(selector).all()
                for element in elements:
                    if element.is_visible():
                        return False

            # 如果没有明确结果，认为成功
            return True

        except Exception as e:
            logger.debug(f"检查提交结果失败: {e}")
            return False

    def validate_form(self, container: Locator = None) -> Tuple[bool, List[str]]:
        """
        验证表单

        Args:
            container: 表单容器

        Returns:
            (是否有效, 错误消息列表)
        """
        if container is None:
            container = self.page

        errors = []

        try:
            # 检查表单项错误
            error_elements = container.locator(".el-form-item__error").all()
            for error_el in error_elements:
                if error_el.is_visible():
                    error_text = error_el.inner_text().strip()
                    if error_text:
                        errors.append(error_text)

            # 检查必填项
            required_items = container.locator(".el-form-item.is-required").all()
            for item in required_items:
                if not item.is_visible():
                    continue

                # 获取标签
                label_el = item.locator(".el-form-item__label").first
                if label_el.count() > 0:
                    label_text = label_el.inner_text().strip().rstrip(":：*")

                    # 检查值是否为空
                    value = self._get_field_value(item)
                    if value is None or str(value).strip() == "":
                        errors.append(f"{label_text} 为必填项")

            return len(errors) == 0, errors

        except Exception as e:
            logger.error(f"验证表单异常: {e}")
            return False, [f"验证异常: {str(e)}"]


# 创建表单工具的快捷函数
def create_form_utils(page: Page, finder: ElementFinder) -> FormUtils:
    """
    创建表单工具

    Args:
        page: Playwright页面对象
        finder: 元素查找器

    Returns:
        表单工具实例
    """
    return FormUtils(page, finder)