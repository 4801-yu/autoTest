"""
创建测试器 - 专门处理新增操作
"""
from typing import Dict, Tuple, Optional, Any

from playwright.sync_api import Page

from utils.element.element_finder import ElementFinder, create_element_finder
from utils.logger import get_logger
from config.test_config import test_config
from .base_tester import BaseCRUDTester
from utils.ui.form_handler import FormHandler

logger = get_logger("CreateTester")


class CreateTester(BaseCRUDTester):
    """创建测试器 - 专门处理新增操作"""

    def __init__(self, page: Page, finder: ElementFinder):
        super().__init__(page, finder)
        self.filled_data = {}
        self.form_handler = FormHandler(page, finder)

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

    def _fill_form(self) -> Dict[str, Any]:
        """填充表单"""
        try:
            dialog = self.page.locator(".el-dialog:visible, .el-drawer:visible").first
            if not dialog.is_visible():
                return {}

            filled_data = self.form_handler.fill_form_smart(container=dialog)
            if not filled_data:
                logger.warning("未能自动填充表单字段")
            return filled_data

        except Exception as e:
            logger.error(f"填充表单异常: {e}")
            return {}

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
        page.goto(settings.front_end_url + "/base/basic-data/material")
        page.wait_for_timeout(60000)
        finder = create_element_finder(page)
        tester = CreateTester(page, finder)

        # 注意：这里需要一个实际的测试页面来测试创建功能
        # 以下只是一个示例，实际使用时需要根据具体页面调整
        print("创建测试器初始化完成")

    print("测试完成")
