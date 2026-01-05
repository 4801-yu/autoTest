"""
表单处理器 - 智能处理各种表单元素
"""
import re
import time
from typing import Dict, List, Optional, Tuple, Any, Union
from playwright.sync_api import Page, Locator
from utils.element.element_finder import ElementFinder
from utils.logger import get_logger
from config.element_config import element_config
from config.data_config import data_config

logger = get_logger("FormHandler")

class FormHandler:
    """表单处理器 - 智能处理各种表单元素"""

    def __init__(self, page: Page, finder: ElementFinder):
        """
        初始化表单处理器

        Args:
            page: Playwright页面对象
            finder: 元素查找器
        """
        self.page = page
        self.finder = finder

    def fill_form(self, form_data: Dict[str, Any],
                  container: Locator = None) -> Dict[str, Any]:
        """
        智能填充表单

        Args:
            form_data: 表单数据字典
            container: 表单容器，None表示整个页面

        Returns:
            实际填充的数据字典
        """
        if container is None:
            container = self.page

        filled_data = {}

        try:
            # 获取所有表单项
            form_items = self._get_form_items(container)
            logger.info(f"找到 {len(form_items)} 个表单项")

            # 按顺序填充每个字段
            for field_name, field_value in form_data.items():
                try:
                    # 查找对应的表单项
                    form_item = self._find_form_item_by_label(form_items, field_name)
                    if not form_item:
                        logger.warning(f"未找到表单项: {field_name}")
                        continue

                    # 填充表单项
                    success, actual_value = self._fill_form_item(form_item, field_value)
                    if success:
                        filled_data[field_name] = actual_value
                        logger.debug(f"成功填充字段: {field_name} = {actual_value}")
                    else:
                        logger.warning(f"填充字段失败: {field_name}")

                except Exception as e:
                    logger.error(f"处理字段 {field_name} 异常: {e}")
                    continue

            # 如果表单数据中有但未找到的字段，尝试通过placeholder查找
            remaining_fields = set(form_data.keys()) - set(filled_data.keys())
            if remaining_fields:
                logger.info(f"尝试通过placeholder查找剩余字段: {remaining_fields}")
                for field_name in remaining_fields:
                    try:
                        field_value = form_data[field_name]
                        # 通过placeholder查找输入框
                        input_el = self._find_input_by_placeholder(container, field_name)
                        if input_el:
                            input_el.fill(str(field_value))
                            filled_data[field_name] = field_value
                            logger.debug(f"通过placeholder填充: {field_name}")
                    except Exception as e:
                        logger.debug(f"通过placeholder填充失败: {field_name}, {e}")

            logger.info(f"成功填充 {len(filled_data)}/{len(form_data)} 个字段")
            return filled_data

        except Exception as e:
            logger.error(f"填充表单异常: {e}")
            return filled_data

    def fill_form_smart(self, container: Locator = None) -> Dict[str, Any]:
        """
        智能填充表单（自动识别字段并生成数据）

        Args:
            container: 表单容器

        Returns:
            填充的数据字典
        """
        if container is None:
            container = self.page

        filled_data = {}

        try:
            # 获取所有表单项
            form_items = self._get_form_items(container)

            for item in form_items:
                if not item.is_visible():
                    continue

                try:
                    # 获取字段标签
                    label = self._get_form_item_label(item)
                    if not label:
                        continue

                    # 生成合适的测试数据
                    test_value = self._generate_smart_data(label)
                    if not test_value:
                        continue

                    # 填充字段
                    success, actual_value = self._fill_form_item(item, test_value)
                    if success:
                        filled_data[label] = actual_value
                        logger.debug(f"智能填充: {label} = {actual_value}")

                except Exception as e:
                    logger.debug(f"智能填充字段异常: {e}")
                    continue

            logger.info(f"智能填充了 {len(filled_data)} 个字段")
            return filled_data

        except Exception as e:
            logger.error(f"智能填充表单异常: {e}")
            return filled_data

    def get_form_data(self, container: Locator = None) -> Dict[str, Any]:
        """
        获取表单当前数据

        Args:
            container: 表单容器

        Returns:
            表单数据字典
        """
        if container is None:
            container = self.page

        form_data = {}

        try:
            # 获取所有表单项
            form_items = self._get_form_items(container)

            for item in form_items:
                if not item.is_visible():
                    continue

                try:
                    # 获取字段标签
                    label = self._get_form_item_label(item)
                    if not label:
                        continue

                    # 获取字段值
                    value = self._get_form_item_value(item)
                    if value is not None:
                        form_data[label] = value

                except Exception as e:
                    logger.debug(f"获取字段值异常: {e}")
                    continue

            return form_data

        except Exception as e:
            logger.error(f"获取表单数据异常: {e}")
            return form_data

    def _get_form_items(self, container: Locator) -> List[Locator]:
        """获取所有表单项"""
        form_items = []

        try:
            # Element UI 表单
            element_items = container.locator(".el-form-item").all()
            if element_items:
                form_items.extend([item for item in element_items if item.is_visible()])

            # 其他常见表单结构
            other_selectors = [
                ".ant-form-item",
                ".form-group",
                ".field",
                "label + input",
                "label + select",
                "label + textarea",
            ]

            for selector in other_selectors:
                try:
                    items = container.locator(selector).all()
                    visible_items = [item for item in items if item.is_visible()]
                    if visible_items:
                        form_items.extend(visible_items)
                except:
                    continue

        except Exception as e:
            logger.debug(f"获取表单项失败: {e}")

        return form_items

    def _get_form_item_label(self, form_item: Locator) -> Optional[str]:
        """获取表单项标签"""
        try:
            # Element UI 标签
            label_el = form_item.locator(".el-form-item__label").first
            if label_el.count() > 0:
                label_text = label_el.inner_text().strip().rstrip(":：*")
                if label_text:
                    return label_text

            # 普通label标签
            label_el = form_item.locator("label").first
            if label_el.count() > 0:
                label_text = label_el.inner_text().strip().rstrip(":：*")
                if label_text:
                    return label_text

            # 通过相邻文本查找
            text_nodes = form_item.evaluate("""
                (element) => {
                    const texts = [];
                    const walker = document.createTreeWalker(
                        element,
                        NodeFilter.SHOW_TEXT,
                        null,
                        false
                    );
                    let node;
                    while (node = walker.nextNode()) {
                        if (node.textContent.trim()) {
                            texts.push(node.textContent.trim());
                        }
                    }
                    return texts;
                }
            """)

            if text_nodes:
                # 取第一个非空的文本节点
                for text in text_nodes:
                    clean_text = text.strip().rstrip(":：*")
                    if clean_text and len(clean_text) < 20:  # 标签通常不会太长
                        return clean_text

            return None

        except Exception as e:
            logger.debug(f"获取表单项标签失败: {e}")
            return None

    def _find_form_item_by_label(self, form_items: List[Locator],
                                label: str) -> Optional[Locator]:
        """根据标签查找表单项"""
        label_lower = label.lower()

        for item in form_items:
            if not item.is_visible():
                continue

            try:
                item_label = self._get_form_item_label(item)
                if item_label and label_lower in item_label.lower():
                    return item
            except:
                continue

        return None

    def _find_input_by_placeholder(self, container: Locator,
                                  placeholder: str) -> Optional[Locator]:
        """根据placeholder查找输入框"""
        placeholder_lower = placeholder.lower()

        try:
            # 查找所有输入框
            inputs = container.locator("input, textarea, select").all()

            for input_el in inputs:
                if not input_el.is_visible():
                    continue

                # 获取placeholder属性
                placeholder_attr = input_el.get_attribute("placeholder") or ""
                if placeholder_lower in placeholder_attr.lower():
                    return input_el

                # 获取其他属性
                other_attrs = ["name", "id", "data-test", "data-id"]
                for attr in other_attrs:
                    attr_value = input_el.get_attribute(attr) or ""
                    if placeholder_lower in attr_value.lower():
                        return input_el

        except Exception as e:
            logger.debug(f"通过placeholder查找输入框失败: {e}")

        return None

    def _fill_form_item(self, form_item: Locator, value: Any) -> Tuple[bool, Any]:
        """填充单个表单项"""
        try:
            # 检查字段类型并填充
            actual_value = None

            # 1. 检查是否是下拉框
            if form_item.locator(".el-select").count() > 0:
                actual_value = self._fill_select_field(form_item, value)

            # 2. 检查是否是日期选择器
            elif form_item.locator(".el-date-editor").count() > 0:
                actual_value = self._fill_date_field(form_item, value)

            # 3. 检查是否是单选框组
            elif form_item.locator(".el-radio-group, .el-radio-button-group").count() > 0:
                actual_value = self._fill_radio_group(form_item, value)

            # 4. 检查是否是复选框组
            elif form_item.locator(".el-checkbox-group, .el-checkbox-button-group").count() > 0:
                actual_value = self._fill_checkbox_group(form_item, value)

            # 5. 检查是否是Switch开关
            elif form_item.locator(".el-switch").count() > 0:
                actual_value = self._fill_switch_field(form_item, value)

            # 6. 检查是否是级联选择器
            elif form_item.locator(".el-cascader").count() > 0:
                actual_value = self._fill_cascader_field(form_item, value)

            # 7. 检查是否是数字输入框
            elif form_item.locator(".el-input-number").count() > 0:
                actual_value = self._fill_number_field(form_item, value)

            # 8. 默认处理输入框
            else:
                actual_value = self._fill_input_field(form_item, value)

            if actual_value is not None:
                return True, actual_value
            else:
                return False, None

        except Exception as e:
            logger.error(f"填充表单项异常: {e}")
            return False, None

    def _fill_select_field(self, form_item: Locator, value: Any) -> Optional[str]:
        """填充下拉框字段"""
        try:
            select_el = form_item.locator(".el-select").first
            if not select_el.is_visible():
                return None

            # 检查是否禁用
            select_class = select_el.get_attribute("class") or ""
            if "is-disabled" in select_class:
                return None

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

    def _fill_date_field(self, form_item: Locator, value: Any) -> Optional[str]:
        """填充日期字段"""
        try:
            date_el = form_item.locator(".el-date-editor").first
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

    def _fill_radio_group(self, form_item: Locator, value: Any) -> Optional[str]:
        """填充单选框组"""
        try:
            radio_group = form_item.locator(".el-radio-group, .el-radio-button-group").first
            if not radio_group.is_visible():
                return None

            # 获取所有单选框
            radios = radio_group.locator(".el-radio, .el-radio-button").all()
            if not radios:
                return None

            value_str = str(value).lower()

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
            logger.debug(f"填充单选框组失败: {e}")
            return None

    def _fill_checkbox_group(self, form_item: Locator, value: Any) -> Optional[List[str]]:
        """填充复选框组"""
        try:
            checkbox_group = form_item.locator(".el-checkbox-group, .el-checkbox-button-group").first
            if not checkbox_group.is_visible():
                return None

            # 获取所有复选框
            checkboxes = checkbox_group.locator(".el-checkbox, .el-checkbox-button").all()
            if not checkboxes:
                return None

            selected_values = []

            # 如果value是列表，选择多个；否则选择第一个
            if isinstance(value, list):
                for val in value:
                    val_str = str(val).lower()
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
                            if val_str in checkbox_text and "is-checked" not in checkbox_class:
                                checkbox.click()
                                time.sleep(0.05)
                                selected_values.append(checkbox_text)
            else:
                # 选择第一个可用的复选框
                for checkbox in checkboxes:
                    if checkbox.is_visible():
                        checkbox_class = checkbox.get_attribute("class") or ""
                        if "is-disabled" not in checkbox_class and "is-checked" not in checkbox_class:
                            checkbox_text_el = checkbox.locator(".el-checkbox__label, .el-checkbox-button__inner").first
                            checkbox_text = checkbox_text_el.inner_text().strip() if checkbox_text_el.count() > 0 else ""
                            checkbox.click()
                            time.sleep(0.05)
                            selected_values.append(checkbox_text)
                            break

            return selected_values if selected_values else None

        except Exception as e:
            logger.debug(f"填充复选框组失败: {e}")
            return None

    def _fill_switch_field(self, form_item: Locator, value: Any) -> Optional[bool]:
        """填充Switch开关字段"""
        try:
            switch_el = form_item.locator(".el-switch").first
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
            logger.debug(f"填充Switch字段失败: {e}")
            return None

    def _fill_cascader_field(self, form_item: Locator, value: Any) -> Optional[List[str]]:
        """填充级联选择器字段"""
        try:
            cascader_el = form_item.locator(".el-cascader").first
            if not cascader_el.is_visible():
                return None

            cascader_class = cascader_el.get_attribute("class") or ""
            if "is-disabled" in cascader_class:
                return None

            # 点击级联选择器
            cascader_el.click()
            time.sleep(0.1)

            # 选择第一级
            panel = self.page.locator(".el-cascader-panel:visible").first
            if panel.count() == 0:
                return None

            first_level_nodes = panel.locator(".el-cascader-node").all()
            if first_level_nodes:
                # 选择第一个可用的节点
                for node in first_level_nodes:
                    if node.is_visible():
                        node_class = node.get_attribute("class") or ""
                        if "is-disabled" not in node_class:
                            node_text = node.inner_text().strip()
                            node.click()
                            time.sleep(0.1)
                            return [node_text]

            return None

        except Exception as e:
            logger.debug(f"填充级联选择器失败: {e}")
            return None

    def _fill_number_field(self, form_item: Locator, value: Any) -> Optional[str]:
        """填充数字输入框"""
        try:
            number_input = form_item.locator(".el-input-number input").first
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

    def _fill_input_field(self, form_item: Locator, value: Any) -> Optional[str]:
        """填充普通输入框"""
        try:
            # 查找输入框
            input_el = None
            input_selectors = [
                "input:not([type='hidden'])",
                "textarea",
                ".el-input__inner",
            ]

            for selector in input_selectors:
                input_el = form_item.locator(selector).first
                if input_el.count() > 0 and input_el.is_visible():
                    break

            if not input_el or input_el.count() == 0:
                return None

            # 检查是否禁用
            disabled = input_el.get_attribute("disabled")
            if disabled is not None:
                return None

            # 检查输入框类型
            input_type = input_el.get_attribute("type") or "text"

            # 特殊处理不同类型的输入框
            if input_type == "email":
                if not self._is_valid_email(value):
                    # 生成一个测试邮箱
                    value = data_config.generate_random_email()

            value_str = str(value)
            input_el.fill(value_str)
            time.sleep(0.05)

            return value_str

        except Exception as e:
            logger.debug(f"填充输入框失败: {e}")
            return None

    def _get_form_item_value(self, form_item: Locator) -> Any:
        """获取表单项的值"""
        try:
            # 检查是否是下拉框
            if form_item.locator(".el-select").count() > 0:
                select_input = form_item.locator(".el-select input").first
                if select_input.count() > 0:
                    return select_input.input_value()

            # 检查是否是日期选择器
            elif form_item.locator(".el-date-editor").count() > 0:
                date_input = form_item.locator(".el-date-editor input").first
                if date_input.count() > 0:
                    return date_input.input_value()

            # 检查单选框组
            elif form_item.locator(".el-radio-group").count() > 0:
                checked_radio = form_item.locator(".el-radio.is-checked").first
                if checked_radio.count() > 0:
                    label_el = checked_radio.locator(".el-radio__label").first
                    if label_el.count() > 0:
                        return label_el.inner_text().strip()

            # 检查复选框组
            elif form_item.locator(".el-checkbox-group").count() > 0:
                checked_checkboxes = form_item.locator(".el-checkbox.is-checked")
                values = []
                for i in range(checked_checkboxes.count()):
                    checkbox = checked_checkboxes.nth(i)
                    label_el = checkbox.locator(".el-checkbox__label").first
                    if label_el.count() > 0:
                        values.append(label_el.inner_text().strip())
                return values if values else None

            # 检查Switch开关
            elif form_item.locator(".el-switch").count() > 0:
                switch_el = form_item.locator(".el-switch").first
                switch_class = switch_el.get_attribute("class") or ""
                return "is-checked" in switch_class

            # 默认处理输入框
            else:
                input_el = form_item.locator("input, textarea").first
                if input_el.count() > 0:
                    return input_el.input_value()

            return None

        except Exception as e:
            logger.debug(f"获取表单项值失败: {e}")
            return None

    def _generate_smart_data(self, label: str) -> Optional[str]:
        """根据标签生成智能测试数据"""
        label_lower = label.lower()

        # 根据字段关键词生成数据
        for field_type, keywords in element_config.FIELD_KEYWORDS.items():
            for keyword in keywords:
                if keyword.lower() in label_lower:
                    if field_type == "email":
                        return data_config.generate_random_email()
                    elif field_type == "phone":
                        return data_config.generate_random_phone()
                    elif field_type == "name":
                        return f"测试{data_config.generate_random_string(4)}"
                    elif field_type == "code":
                        return f"TEST_{data_config.generate_random_string(6)}"
                    elif field_type == "amount":
                        return f"{data_config.generate_random_float(1, 1000, 2)}"
                    elif field_type == "date":
                        return data_config.generate_date()
                    elif field_type == "address":
                        return f"测试地址{data_config.generate_random_string(4)}"
                    elif field_type == "quantity":
                        return str(data_config.generate_random_number(1, 100))
                    elif field_type == "remark":
                        return f"测试备注{data_config.generate_random_string(6)}"

        # 默认生成文本
        return f"测试{data_config.generate_random_string(6)}"

    def _is_valid_email(self, email: str) -> bool:
        """检查邮箱格式是否有效"""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, str(email)))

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
            # 获取所有表单项
            form_items = self._get_form_items(container)

            for item in form_items:
                if not item.is_visible():
                    continue

                try:
                    # 检查是否有错误提示
                    error_el = item.locator(".el-form-item__error").first
                    if error_el.count() > 0 and error_el.is_visible():
                        error_text = error_el.inner_text().strip()
                        if error_text:
                            errors.append(error_text)
                except:
                    continue

            return len(errors) == 0, errors

        except Exception as e:
            logger.error(f"验证表单异常: {e}")
            return False, [f"验证异常: {str(e)}"]

# 创建表单处理器的快捷函数
def create_form_handler(page: Page, finder: ElementFinder) -> FormHandler:
    """
    创建表单处理器

    Args:
        page: Playwright页面对象
        finder: 元素查找器

    Returns:
        表单处理器实例
    """
    return FormHandler(page, finder)