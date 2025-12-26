"""
表单处理器 - 处理表单的智能填充和验证
"""
import re
import random
import string
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from playwright.sync_api import Page, Locator
from utils.element.element_finder import ElementFinder
from utils.logger import get_logger
from config.data_config import data_config
from config.element_config import element_config

logger = get_logger("FormHandler")


class FormHandler:
    """表单处理器 - 智能处理表单操作"""

    def __init__(self, page: Page, finder: ElementFinder):
        """
        初始化表单处理器

        Args:
            page: Playwright页面对象
            finder: 元素查找器
        """
        self.page = page
        self.finder = finder
        self.filled_data = {}

    def fill_form_smartly(self, form_container: Optional[Locator] = None) -> Dict[str, str]:
        """
        智能填充表单

        Args:
            form_container: 表单容器，如果为None则在整个页面查找

        Returns:
            填充的数据字典
        """
        self.filled_data = {}

        try:
            container = form_container or self.page

            # 查找表单区域
            form_selectors = [
                ".el-form",
                "form",
                ".ant-form",
                ".dialog-form",
            ]

            form = None
            for selector in form_selectors:
                form_elements = container.locator(selector).all()
                for form_el in form_elements:
                    if form_el.is_visible():
                        form = form_el
                        break
                if form:
                    break

            if not form:
                logger.warning("未找到表单区域")
                return self.filled_data

            # 查找所有表单项
            form_items = form.locator(".el-form-item").all()
            if not form_items:
                # 尝试其他表单项选择器
                form_items = form.locator(".ant-form-item").all()

            logger.info(f"找到 {len(form_items)} 个表单项")

            for item in form_items:
                if not item.is_visible():
                    continue

                try:
                    # 处理表单项
                    result = self._process_form_item(item)
                    if result:
                        field_name, field_value = result
                        self.filled_data[field_name] = field_value
                except Exception as e:
                    logger.debug(f"处理表单项出错: {e}")
                    continue

            logger.info(f"成功填充 {len(self.filled_data)} 个字段")

        except Exception as e:
            logger.error(f"智能填充表单异常: {e}")

        return self.filled_data

    def _process_form_item(self, form_item: Locator) -> Optional[Tuple[str, str]]:
        """处理单个表单项"""
        try:
            # 获取字段标签
            label = self._get_field_label(form_item)
            if not label:
                return None

            # 获取字段内容区域
            content = self._get_field_content(form_item)
            if not content:
                return None

            # 根据字段类型生成测试数据
            field_type = self._detect_field_type(content, label)
            field_value = self._generate_field_value(field_type, label)

            if not field_value:
                return None

            # 填充字段
            fill_success = self._fill_field(content, field_type, field_value)
            if not fill_success:
                return None

            return label, field_value

        except Exception as e:
            logger.debug(f"处理表单项失败: {e}")
            return None

    def _get_field_label(self, form_item: Locator) -> Optional[str]:
        """获取字段标签"""
        try:
            # Element UI
            label_el = form_item.locator(".el-form-item__label").first
            if label_el.count() > 0:
                label_text = label_el.inner_text().strip().rstrip("*:：")
                if label_text:
                    return label_text

            # Ant Design
            label_el = form_item.locator(".ant-form-item-label").first
            if label_el.count() > 0:
                label_text = label_el.inner_text().strip().rstrip("*:：")
                if label_text:
                    return label_text

            # 通过相邻文本查找
            label_text = form_item.inner_text().split("\n")[0].strip()
            if label_text and len(label_text) < 20:  # 假设标签不会太长
                return label_text

            return None

        except Exception as e:
            logger.debug(f"获取字段标签失败: {e}")
            return None

    def _get_field_content(self, form_item: Locator) -> Optional[Locator]:
        """获取字段内容区域"""
        try:
            # Element UI
            content = form_item.locator(".el-form-item__content").first
            if content.count() > 0:
                return content

            # Ant Design
            content = form_item.locator(".ant-form-item-control").first
            if content.count() > 0:
                return content

            # 如果没有找到特定选择器，返回整个表单项
            return form_item

        except Exception as e:
            logger.debug(f"获取字段内容失败: {e}")
            return None

    def _detect_field_type(self, content: Locator, label: str) -> str:
        """检测字段类型"""
        label_lower = label.lower()

        # 检查是否是下拉框
        if content.locator(".el-select").count() > 0:
            return "select"

        # 检查是否是日期选择器
        if content.locator(".el-date-editor").count() > 0:
            return "date"

        # 检查是否是单选框
        if content.locator(".el-radio, .el-radio-button").count() > 0:
            return "radio"

        # 检查是否是复选框
        if content.locator(".el-checkbox").count() > 0:
            return "checkbox"

        # 检查是否是Switch开关
        if content.locator(".el-switch").count() > 0:
            return "switch"

        # 检查是否是级联选择器
        if content.locator(".el-cascader").count() > 0:
            return "cascader"

        # 检查是否是文本域
        if content.locator("textarea").count() > 0:
            return "textarea"

        # 检查是否是输入框
        if content.locator("input").count() > 0:
            input_el = content.locator("input").first
            input_type = input_el.get_attribute("type") or "text"

            if input_type == "number":
                return "number"
            elif input_type == "email":
                return "email"
            elif input_type == "tel" or "phone" in label_lower:
                return "phone"
            else:
                return "text"

        # 根据标签关键词判断
        field_keywords = element_config.FIELD_KEYWORDS
        for field_type, keywords in field_keywords.items():
            for keyword in keywords:
                if keyword in label_lower:
                    return field_type

        return "text"

    def _generate_field_value(self, field_type: str, label: str) -> Optional[str]:
        """生成字段值"""
        try:
            if field_type == "email":
                return self._generate_email()
            elif field_type == "phone":
                return self._generate_phone()
            elif field_type == "name":
                return self._generate_name(label)
            elif field_type == "code":
                return self._generate_code(label)
            elif field_type == "amount":
                return self._generate_amount()
            elif field_type == "date":
                return self._generate_date()
            elif field_type == "address":
                return self._generate_address()
            elif field_type == "quantity":
                return self._generate_quantity()
            elif field_type == "remark":
                return self._generate_remark()
            elif field_type == "number":
                return str(random.randint(1, 100))
            elif field_type == "text":
                return self._generate_text(label)
            elif field_type in ["select", "radio", "checkbox", "switch", "cascader"]:
                # 这些类型不需要生成值，操作时会选择选项
                return None
            else:
                return self._generate_text(label)

        except Exception as e:
            logger.debug(f"生成字段值失败: {e}")
            return None

    def _generate_email(self) -> str:
        """生成邮箱"""
        username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
        domain = random.choice(["test.com", "example.com", "demo.com"])
        return f"{username}@{domain}"

    def _generate_phone(self) -> str:
        """生成手机号"""
        prefix = "1"
        middle = random.randint(300, 999)
        suffix = ''.join([str(random.randint(0, 9)) for _ in range(8)])
        return f"{prefix}{middle}{suffix}"

    def _generate_name(self, label: str) -> str:
        """生成名称"""
        prefixes = ["测试", "Demo", "Example", "示例"]
        prefix = random.choice(prefixes)
        suffix = ''.join(random.choices(string.ascii_letters + string.digits, k=4))
        return f"{prefix}{label}{suffix}"

    def _generate_code(self, label: str) -> str:
        """生成编码"""
        prefix = ''.join(random.choices(string.ascii_uppercase, k=2))
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        return f"{prefix}_{suffix}"

    def _generate_amount(self) -> str:
        """生成金额"""
        amount = random.uniform(1, 10000)
        return f"{amount:.2f}"

    def _generate_date(self) -> str:
        """生成日期"""
        days_offset = random.randint(-365, 365)
        target_date = datetime.now() + timedelta(days=days_offset)
        return target_date.strftime("%Y-%m-%d")

    def _generate_address(self) -> str:
        """生成地址"""
        cities = ["北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京"]
        city = random.choice(cities)
        street = random.choice(["中山路", "人民路", "解放路", "建设路", "公园路"])
        number = random.randint(1, 999)
        return f"{city}市{street}{number}号"

    def _generate_quantity(self) -> str:
        """生成数量"""
        return str(random.randint(1, 100))

    def _generate_remark(self) -> str:
        """生成备注"""
        remarks = [
            "自动化测试数据",
            "测试备注信息",
            "仅供测试使用",
            "测试数据请忽略",
            "自动化创建",
        ]
        return random.choice(remarks)

    def _generate_text(self, label: str) -> str:
        """生成文本"""
        return f"测试{label}{random.randint(1, 1000)}"

    def _fill_field(self, content: Locator, field_type: str, field_value: str) -> bool:
        """填充字段"""
        try:
            if field_type == "select":
                return self._fill_select_field(content)
            elif field_type == "date":
                return self._fill_date_field(content, field_value)
            elif field_type == "radio":
                return self._fill_radio_field(content)
            elif field_type == "checkbox":
                return self._fill_checkbox_field(content)
            elif field_type == "switch":
                return self._fill_switch_field(content)
            elif field_type == "cascader":
                return self._fill_cascader_field(content)
            elif field_type == "textarea":
                return self._fill_textarea_field(content, field_value)
            else:
                return self._fill_input_field(content, field_value)

        except Exception as e:
            logger.debug(f"填充字段失败: {e}")
            return False

    def _fill_select_field(self, content: Locator) -> bool:
        """填充下拉框字段"""
        try:
            select_el = content.locator(".el-select").first
            if not select_el.is_visible():
                return False

            # 检查是否禁用
            select_class = select_el.get_attribute("class") or ""
            if "is-disabled" in select_class:
                return False

            # 点击下拉框
            select_el.click()
            self.page.wait_for_timeout(100)

            # 查找下拉菜单
            dropdown = self.page.locator(".el-select-dropdown:visible").last
            options = dropdown.locator(".el-select-dropdown__item:visible").all()

            # 选择第一个可用的选项
            for option in options:
                option_class = option.get_attribute("class") or ""
                if "is-disabled" not in option_class:
                    option.click()
                    self.page.wait_for_timeout(50)
                    return True

            return False

        except Exception as e:
            logger.debug(f"填充下拉框字段失败: {e}")
            return False

    def _fill_date_field(self, content: Locator, field_value: str) -> bool:
        """填充日期字段"""
        try:
            date_el = content.locator(".el-date-editor").first
            if not date_el.is_visible():
                return False

            date_input = date_el.locator("input").first
            if not date_input.is_visible():
                return False

            # 检查是否禁用
            disabled = date_input.get_attribute("disabled")
            if disabled is not None:
                return False

            # 填充日期
            date_input.fill(field_value)
            date_input.press("Enter")
            self.page.wait_for_timeout(50)
            return True

        except Exception as e:
            logger.debug(f"填充日期字段失败: {e}")
            return False

    def _fill_radio_field(self, content: Locator) -> bool:
        """填充单选框字段"""
        try:
            radio_els = content.locator(".el-radio, .el-radio-button").all()
            if not radio_els:
                return False

            # 选择第一个可用的
            for radio in radio_els:
                if radio.is_visible():
                    radio_class = radio.get_attribute("class") or ""
                    if "is-disabled" not in radio_class:
                        radio.click()
                        return True

            return False

        except Exception as e:
            logger.debug(f"填充单选框字段失败: {e}")
            return False

    def _fill_checkbox_field(self, content: Locator) -> bool:
        """填充复选框字段"""
        try:
            checkbox_els = content.locator(".el-checkbox").all()
            if not checkbox_els:
                return False

            # 选择第一个可用的
            for checkbox in checkbox_els:
                if checkbox.is_visible():
                    checkbox_class = checkbox.get_attribute("class") or ""
                    if "is-disabled" not in checkbox_class:
                        checkbox.click()
                        return True

            return False

        except Exception as e:
            logger.debug(f"填充复选框字段失败: {e}")
            return False

    def _fill_switch_field(self, content: Locator) -> bool:
        """填充Switch开关字段"""
        try:
            switch_el = content.locator(".el-switch").first
            if not switch_el.is_visible():
                return False

            switch_class = switch_el.get_attribute("class") or ""
            if "is-disabled" in switch_class:
                return False

            switch_el.click()
            return True

        except Exception as e:
            logger.debug(f"填充Switch字段失败: {e}")
            return False

    def _fill_cascader_field(self, content: Locator) -> bool:
        """填充级联选择器字段"""
        try:
            cascader_el = content.locator(".el-cascader").first
            if not cascader_el.is_visible():
                return False

            cascader_class = cascader_el.get_attribute("class") or ""
            if "is-disabled" in cascader_class:
                return False

            cascader_el.click()
            self.page.wait_for_timeout(100)

            # 选择第一级
            panel_option = self.page.locator(".el-cascader-panel .el-cascader-node:visible").first
            if panel_option:
                panel_option.click()
                return True

            return False

        except Exception as e:
            logger.debug(f"填充级联选择器字段失败: {e}")
            return False

    def _fill_textarea_field(self, content: Locator, field_value: str) -> bool:
        """填充文本域字段"""
        try:
            textarea_el = content.locator("textarea").first
            if not textarea_el.is_visible():
                return False

            # 检查是否禁用
            disabled = textarea_el.get_attribute("disabled")
            if disabled is not None:
                return False

            textarea_el.fill(field_value)
            return True

        except Exception as e:
            logger.debug(f"填充文本域字段失败: {e}")
            return False

    def _fill_input_field(self, content: Locator, field_value: str) -> bool:
        """填充输入框字段"""
        try:
            input_el = content.locator("input").first
            if not input_el.is_visible():
                return False

            # 检查是否禁用
            disabled = input_el.get_attribute("disabled")
            if disabled is not None:
                return False

            input_el.fill(field_value)
            return True

        except Exception as e:
            logger.debug(f"填充输入框字段失败: {e}")
            return False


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


if __name__ == "__main__":
    # 测试表单处理器
    from utils.browser.browser_manager import SyncBrowserManager
    from utils.element.element_finder import create_element_finder

    print("测试表单处理器...")

    with SyncBrowserManager(headless=True) as manager:
        page = manager.new_page()
        finder = create_element_finder(page)
        handler = FormHandler(page, finder)

        print("表单处理器初始化完成")

    print("测试完成")