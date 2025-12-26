"""
创建测试器 - 专门处理新增操作
"""
import random
import string
from typing import Dict, Tuple, Optional, Any
from datetime import datetime

from playwright.sync_api import Page, Locator

from config.settings import settings
from utils.element.element_finder import ElementFinder

from utils.element.element_finder import create_element_finder
from utils.logger import get_logger
from config.data_config import data_config
from config.test_config import test_config
from utils.crud.base_tester import BaseCRUDTester

logger = get_logger("CreateTester")


class CreateTester(BaseCRUDTester):
    """创建测试器 - 专门处理新增操作"""

    def __init__(self, page: Page, finder: ElementFinder):
        super().__init__(page, finder)
        self.filled_data = {}

    def test_create(self, max_retries: int = None) -> Tuple[str, str, Dict]:
        """
        测试新增操作

        Args:
            max_retries: 最大重试次数

        Returns:
            (状态, 消息, 数据)
        """
        max_retries = max_retries or test_config.CRUD_TEST["create_retry"]

        for attempt in range(max_retries):
            logger.info(f"第 {attempt + 1} 次尝试新增操作")

            try:
                # 1. 查找新增按钮
                create_btn = self.find_button(["新增", "添加", "创建", "新建"])
                if not create_btn:
                    return "skip", "未找到新增按钮", {}

                # 2. 点击新增按钮并等待弹窗
                create_btn.click()
                self.page.wait_for_timeout(100)

                if not self.wait_for_dialog(timeout=10000):
                    # 尝试再次点击
                    logger.warning("第一次点击未弹出，尝试再次点击...")
                    create_btn.click()
                    self.page.wait_for_timeout(100)
                    if not self.wait_for_dialog(timeout=5000):
                        return "skip", "点击新增后未弹出表单", {}

                # 3. 填充表单
                self.filled_data = self._fill_form()
                if not self.filled_data:
                    logger.warning("没有填充任何字段")
                    self.close_dialog()
                    continue  # 重试

                logger.info(f"已填充 {len(self.filled_data)} 个字段")

                # 4. 提交表单
                submit_success, submit_msg = self._submit_form()

                if submit_success:
                    # 验证结果
                    verify_result = self._verify_creation()

                    result_msg = f"新增成功 - {submit_msg}"
                    if verify_result["success"]:
                        result_msg += "，数据验证成功"
                    else:
                        result_msg += f"，数据验证: {verify_result['message']}"

                    return "success", result_msg, {
                        "filled_data": self.filled_data,
                        "verify_result": verify_result,
                    }
                else:
                    # 提交失败，关闭弹窗并重试
                    logger.warning(f"提交失败: {submit_msg}")
                    self.close_dialog()
                    self.page.wait_for_timeout(500)

                    if attempt < max_retries - 1:
                        continue  # 继续重试
                    else:
                        return "failed", f"新增失败: {submit_msg}", {
                            "filled_data": self.filled_data,
                        }

            except Exception as e:
                logger.error(f"新增操作异常: {e}")
                self.close_dialog()

                if attempt < max_retries - 1:
                    self.page.wait_for_timeout(1000)  # 等待后重试
                    continue
                else:
                    return "error", f"新增操作异常: {str(e)}", {}

        return "failed", f"新增操作重试 {max_retries} 次均失败", {}

    def _fill_form(self) -> Dict[str, str]:
        """填充表单"""
        filled_data = {}

        try:
            # 获取弹窗
            dialog = self.page.locator(".el-dialog:visible, .el-drawer:visible").first
            if not dialog.is_visible():
                return filled_data

            # 获取所有表单项
            form_items = dialog.locator(".el-form-item").all()
            logger.info(f"找到 {len(form_items)} 个表单项")

            last_label = "unknown"

            for item in form_items:
                if not item.is_visible():
                    continue

                try:
                    # 获取标签
                    label_el = item.locator(".el-form-item__label")
                    label = ""
                    if label_el.count() > 0:
                        label_text = label_el.first.inner_text().strip().rstrip(":：")
                        if label_text:
                            label = label_text
                            last_label = label

                    # 如果没有标签，使用上一个标签
                    if not label:
                        label = f"{last_label}_continued"

                    # 处理表单项
                    content = item.locator(".el-form-item__content")
                    result = self._process_form_item(content, label)

                    if result:
                        field_name, field_value = result
                        filled_data[field_name] = field_value
                        logger.debug(f"字段 [{label}] 已填充: {field_value}")

                except Exception as e:
                    logger.debug(f"处理表单项出错: {e}")
                    continue

            # 如果没有任何字段被填充，尝试重新填充
            if not filled_data:
                logger.warning("第一次填充无结果，尝试重新填充...")
                self.page.wait_for_timeout(200)
                return self._fill_form()

            return filled_data

        except Exception as e:
            logger.error(f"填充表单异常: {e}")
            return filled_data

    def _process_form_item(self, content: Locator, label: str) -> Optional[Tuple[str, str]]:
        """处理单个表单项"""
        # 检查是否是下拉框
        if content.locator(".el-select").count() > 0:
            return self._handle_select_field(content, label)

        # 检查是否是日期选择器
        if content.locator(".el-date-editor").count() > 0:
            return self._handle_date_field(content, label)

        # 检查是否是输入框
        if content.locator("input").count() > 0:
            return self._handle_input_field(content, label)

        # 检查是否是文本域
        if content.locator("textarea").count() > 0:
            return self._handle_textarea_field(content, label)

        # 检查是否是单选框
        if content.locator(".el-radio, .el-radio-button").count() > 0:
            return self._handle_radio_field(content, label)

        # 检查是否是复选框
        if content.locator(".el-checkbox").count() > 0:
            return self._handle_checkbox_field(content, label)

        # 检查是否是Switch开关
        if content.locator(".el-switch").count() > 0:
            return self._handle_switch_field(content, label)

        # 检查是否是级联选择器
        if content.locator(".el-cascader").count() > 0:
            return self._handle_cascader_field(content, label)

        return None

    def _handle_select_field(self, content: Locator, label: str) -> Optional[Tuple[str, str]]:
        """处理下拉框字段"""
        try:
            select_el = content.locator(".el-select").first
            if not select_el.is_visible():
                return None

            # 检查是否禁用
            select_class = select_el.get_attribute("class") or ""
            if "is-disabled" in select_class:
                return None

            # 检查是否已有值
            input_el = select_el.locator("input").first
            if input_el.count() > 0:
                current_value = input_el.input_value()
                if current_value and current_value.strip():
                    return label, current_value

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
                    option_text = option.inner_text().strip()
                    option.click()
                    self.page.wait_for_timeout(50)
                    return label, option_text

            return None

        except Exception as e:
            logger.debug(f"处理下拉框字段失败: {e}")
            return None

    def _handle_date_field(self, content: Locator, label: str) -> Optional[Tuple[str, str]]:
        """处理日期字段"""
        try:
            date_el = content.locator(".el-date-editor").first
            if not date_el.is_visible():
                return None

            date_input = date_el.locator("input").first
            if not date_input.is_visible():
                return None

            # 检查是否禁用
            disabled = date_input.get_attribute("disabled")
            if disabled is not None:
                return None

            # 检查是否已有值
            current_value = date_input.input_value()
            if current_value and current_value.strip():
                return label, current_value

            # 填充当前日期
            today = datetime.now().strftime("%Y-%m-%d")
            date_input.fill(today)
            date_input.press("Enter")
            return label, today

        except Exception as e:
            logger.debug(f"处理日期字段失败: {e}")
            return None

    def _handle_input_field(self, content: Locator, label: str) -> Optional[Tuple[str, str]]:
        """处理输入框字段"""
        try:
            input_el = content.locator("input").first
            if not input_el.is_visible():
                return None

            # 检查是否禁用
            disabled = input_el.get_attribute("disabled")
            if disabled is not None:
                return None

            # 检查是否已有值
            current_value = input_el.input_value()
            if current_value and current_value.strip():
                return label, current_value

            # 生成测试数据
            input_type = input_el.get_attribute("type") or "text"
            input_class = input_el.get_attribute("class") or ""

            if input_type == "number" or "el-input-number" in input_class:
                # 数字输入框
                test_value = str(random.randint(1, 100))
            else:
                # 普通输入框
                test_value = self._generate_test_data(label)

            input_el.fill(test_value)
            return label, test_value

        except Exception as e:
            logger.debug(f"处理输入框字段失败: {e}")
            return None

    def _handle_textarea_field(self, content: Locator, label: str) -> Optional[Tuple[str, str]]:
        """处理文本域字段"""
        try:
            textarea_el = content.locator("textarea").first
            if not textarea_el.is_visible():
                return None

            # 检查是否禁用
            disabled = textarea_el.get_attribute("disabled")
            if disabled is not None:
                return None

            test_value = f"自动化测试备注{self._generate_random_string(4)}"
            textarea_el.fill(test_value)
            return label, test_value

        except Exception as e:
            logger.debug(f"处理文本域字段失败: {e}")
            return None

    def _handle_radio_field(self, content: Locator, label: str) -> Optional[Tuple[str, str]]:
        """处理单选框字段"""
        try:
            radio_els = content.locator(".el-radio, .el-radio-button").all()
            if not radio_els:
                return None

            # 检查是否已有选中的
            for radio in radio_els:
                radio_class = radio.get_attribute("class") or ""
                if "is-checked" in radio_class:
                    return label, "已选择"

            # 选择第一个可用的
            for radio in radio_els:
                if radio.is_visible():
                    radio_class = radio.get_attribute("class") or ""
                    if "is-disabled" not in radio_class:
                        radio.click()
                        return label, "已选择"

            return None

        except Exception as e:
            logger.debug(f"处理单选框字段失败: {e}")
            return None

    def _handle_checkbox_field(self, content: Locator, label: str) -> Optional[Tuple[str, str]]:
        """处理复选框字段"""
        try:
            checkbox_els = content.locator(".el-checkbox").all()
            if not checkbox_els:
                return None

            # 检查是否已有选中的
            for checkbox in checkbox_els:
                checkbox_class = checkbox.get_attribute("class") or ""
                if "is-checked" in checkbox_class:
                    return label, "已勾选"

            # 选择第一个可用的
            for checkbox in checkbox_els:
                if checkbox.is_visible():
                    checkbox_class = checkbox.get_attribute("class") or ""
                    if "is-disabled" not in checkbox_class:
                        checkbox.click()
                        return label, "已勾选"

            return None

        except Exception as e:
            logger.debug(f"处理复选框字段失败: {e}")
            return None

    def _handle_switch_field(self, content: Locator, label: str) -> Optional[Tuple[str, str]]:
        """处理Switch开关字段"""
        try:
            switch_el = content.locator(".el-switch").first
            if not switch_el.is_visible():
                return None

            switch_class = switch_el.get_attribute("class") or ""
            if "is-disabled" in switch_class:
                return None

            if "is-checked" not in switch_class:
                switch_el.click()
                return label, "已开启"
            else:
                return label, "已开启"

        except Exception as e:
            logger.debug(f"处理Switch字段失败: {e}")
            return None

    def _handle_cascader_field(self, content: Locator, label: str) -> Optional[Tuple[str, str]]:
        """处理级联选择器字段"""
        try:
            cascader_el = content.locator(".el-cascader").first
            if not cascader_el.is_visible():
                return None

            cascader_class = cascader_el.get_attribute("class") or ""
            if "is-disabled" in cascader_class:
                return None

            cascader_el.click()
            self.page.wait_for_timeout(100)

            # 选择第一级
            panel_option = self.page.locator(".el-cascader-panel .el-cascader-node:visible").first
            if panel_option:
                panel_option.click()
                return label, "已选择"

            return None

        except Exception as e:
            logger.debug(f"处理级联选择器字段失败: {e}")
            return None

    def _generate_test_data(self, field_label: str) -> str:
        """生成测试数据"""
        field_label_lower = field_label.lower()

        # 根据字段名称智能判断
        if "邮箱" in field_label or "email" in field_label_lower:
            return f"{self._generate_random_string(6)}@test.com"
        elif "电话" in field_label or "手机" in field_label or "phone" in field_label_lower:
            return f"1{random.randint(3000000000, 9999999999)}"
        elif "编码" in field_label or "编号" in field_label or "code" in field_label_lower:
            return f"TEST_{self._generate_random_string(6)}"
        elif "名称" in field_label or "name" in field_label_lower:
            return f"测试{self._generate_random_string(4)}"
        elif "地址" in field_label or "address" in field_label_lower:
            return f"测试地址{self._generate_random_string(4)}"
        elif "备注" in field_label or "描述" in field_label or "remark" in field_label_lower:
            return f"自动化测试备注{self._generate_random_string(4)}"
        elif "数量" in field_label or "qty" in field_label_lower:
            return str(random.randint(1, 100))
        elif "价格" in field_label or "金额" in field_label or "price" in field_label_lower:
            return f"{random.uniform(1, 1000):.2f}"
        elif "比例" in field_label or "率" in field_label or "rate" in field_label_lower:
            return f"{random.uniform(0, 100):.2f}"
        else:
            return f"测试{self._generate_random_string(4)}"

    def _generate_random_string(self, length: int = 8) -> str:
        """生成随机字符串"""
        chars = string.ascii_letters + string.digits
        return ''.join(random.choice(chars) for _ in range(length))

    def _submit_form(self) -> Tuple[bool, str]:
        """提交表单"""
        try:
            # 查找提交按钮
            submit_btn = self._find_submit_button()
            if not submit_btn:
                return False, "未找到提交按钮"

            # 点击提交按钮
            submit_btn.click()
            self.page.wait_for_timeout(800)

            # 检查提交结果
            error_msg = self._check_submit_result()
            if error_msg:
                return False, error_msg

            return True, "提交成功"

        except Exception as e:
            return False, f"提交异常: {str(e)}"

    def _find_submit_button(self) -> Optional[Any]:
        """查找提交按钮"""
        submit_texts = ["确定", "确认", "保存", "提交", "创建", "添加", "OK", "Save", "Submit"]

        for text in submit_texts:
            btn = self.find_button([text], in_dialog=True)
            if btn:
                return btn

        # 尝试查找主按钮样式
        try:
            dialog = self.page.locator(".el-dialog:visible, .el-drawer:visible").first
            if dialog.count() > 0:
                primary_btns = dialog.locator(".el-button--primary").all()
                for btn in primary_btns:
                    if btn.is_visible() and btn.is_enabled():
                        btn_text = btn.inner_text().strip()
                        if not any(cancel in btn_text for cancel in ["取消", "重置", "关闭"]):
                            return btn
        except:
            pass

        return None

    def _check_submit_result(self) -> Optional[str]:
        """检查提交结果"""
        # 检查错误提示
        error_msg = self.check_error_notification()
        if error_msg:
            return f"提交失败: {error_msg}"

        # 检查弹窗是否关闭
        dialogs = self.page.locator(".el-dialog:visible, .el-drawer:visible").all()
        if not dialogs:
            return None  # 弹窗已关闭，认为成功

        # 检查是否有成功提示
        if self.check_success_notification():
            return None  # 有成功提示，认为成功

        # 不确定状态
        return "提交状态不确定，弹窗未关闭且无明确成功提示"

    def _verify_creation(self) -> Dict[str, Any]:
        """验证创建结果"""
        if not test_config.CRUD_TEST["data_verification"]:
            return {"success": True, "message": "跳过验证"}

        try:
            self.page.wait_for_timeout(1000)

            # 检查表格是否有数据
            if self.has_table_data():
                return {"success": True, "message": "数据验证成功"}
            else:
                return {"success": False, "message": "表格中无数据"}

        except Exception as e:
            return {"success": False, "message": f"验证异常: {str(e)}"}


# 创建创建测试器的快捷函数
def create_create_tester(page: Page, finder: ElementFinder) -> CreateTester:
    """
    创建创建测试器

    Args:
        page: Playwright页面对象
        finder: 元素查找器

    Returns:
        创建测试器实例
    """
    return CreateTester(page, finder)


if __name__ == "__main__":
    # 测试创建测试器
    from utils.browser.browser_manager import SyncBrowserManager

    print("测试创建测试器...")
    with SyncBrowserManager(headless=False) as manager:
        page = manager.new_page()
    page.goto(settings.BASE_URL + "/base/basic-data/material")
    page.wait_for_timeout(60000)
    finder = create_element_finder(page)
    tester = CreateTester(page, finder)

    # 注意：这里需要一个实际的测试页面来测试创建功能
    # 以下只是一个示例，实际使用时需要根据具体页面调整
    print("创建测试器初始化完成")

print("测试完成")