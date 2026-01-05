"""
弹窗工具 - 专门处理弹窗相关操作
"""
import time
from typing import Optional, Tuple, Dict, Any, List
from playwright.sync_api import Page, Locator

from utils.element.element_finder import ElementFinder
from utils.logger import get_logger

logger = get_logger("DialogUtils")


class DialogUtils:
    """弹窗工具 - 专门处理弹窗相关操作"""

    def __init__(self, page: Page, finder: ElementFinder):
        """
        初始化弹窗工具

        Args:
            page: Playwright页面对象
            finder: 元素查找器
        """
        self.page = page
        self.finder = finder

    def wait_for_dialog(self, timeout: int = 5000) -> bool:
        """
        等待弹窗出现

        Args:
            timeout: 超时时间（毫秒）

        Returns:
            是否出现
        """
        try:
            self.page.wait_for_selector(
                ".el-dialog:visible, .el-drawer:visible, .vxe-modal--box:visible, "
                ".ant-modal:visible, [role='dialog']:visible",
                timeout=timeout
            )
            time.sleep(0.2)  # 等待弹窗完全显示
            return True
        except Exception as e:
            logger.debug(f"等待弹窗失败: {e}")
            return False

    def get_current_dialog(self) -> Optional[Locator]:
        """
        获取当前弹窗

        Returns:
            弹窗元素或None
        """
        try:
            # 查找所有可见的弹窗
            dialogs = self.page.locator(
                ".el-dialog:visible, .el-drawer:visible, .vxe-modal--box:visible, "
                ".ant-modal:visible, [role='dialog']:visible"
            ).all()

            if dialogs:
                # 返回最上层的弹窗（通常是最后一个）
                return dialogs[-1]

            return None

        except Exception as e:
            logger.debug(f"获取当前弹窗失败: {e}")
            return None

    def get_dialog_title(self, dialog: Locator = None) -> Optional[str]:
        """
        获取弹窗标题

        Args:
            dialog: 弹窗元素，None则获取当前弹窗

        Returns:
            标题文本或None
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return None

        try:
            # 查找标题元素
            title_selectors = [
                ".el-dialog__title",
                ".el-drawer__title",
                ".vxe-modal--header-title",
                ".ant-modal-title",
                ".dialog-title",
                "h1, h2, h3, h4, h5",
            ]

            for selector in title_selectors:
                title_el = dialog.locator(selector).first
                if title_el.count() > 0 and title_el.is_visible():
                    title_text = title_el.inner_text().strip()
                    if title_text:
                        return title_text

            return None

        except Exception as e:
            logger.debug(f"获取弹窗标题失败: {e}")
            return None

    def close_dialog(self, dialog: Locator = None) -> bool:
        """
        关闭弹窗

        Args:
            dialog: 弹窗元素，None则关闭当前弹窗

        Returns:
            是否关闭成功
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return False

        try:
            # 查找关闭按钮
            close_selectors = [
                ".el-dialog__headerbtn .el-dialog__close",
                ".el-drawer__close-btn",
                ".vxe-modal--close-btn",
                ".ant-modal-close",
                "button[aria-label='Close']",
                "button:has-text('关闭'), button:has-text('取消')",
            ]

            for selector in close_selectors:
                close_btn = dialog.locator(selector).first
                if close_btn.count() > 0 and close_btn.is_visible():
                    close_btn.click()
                    time.sleep(0.2)

                    # 检查弹窗是否关闭
                    if not self.is_dialog_visible(dialog):
                        return True

            # 如果找不到关闭按钮，按ESC键
            self.page.keyboard.press("Escape")
            time.sleep(0.2)

            return not self.is_dialog_visible(dialog)

        except Exception as e:
            logger.error(f"关闭弹窗失败: {e}")
            return False

    def is_dialog_visible(self, dialog: Locator = None) -> bool:
        """
        检查弹窗是否可见

        Args:
            dialog: 弹窗元素，None则检查当前弹窗

        Returns:
            是否可见
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            return dialog is not None

        try:
            return dialog.is_visible()
        except:
            return False

    def confirm_dialog(self, dialog: Locator = None) -> bool:
        """
        确认弹窗（点击确定/确认按钮）

        Args:
            dialog: 弹窗元素，None则使用当前弹窗

        Returns:
            是否确认成功
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return False

        try:
            # 查找确认按钮
            confirm_texts = ["确定", "确认", "是", "Yes", "OK", "Confirm", "Save", "提交", "保存"]

            for text in confirm_texts:
                confirm_btn = dialog.locator(f"button:has-text('{text}')").first
                if confirm_btn.count() > 0 and confirm_btn.is_visible():
                    confirm_btn.click()
                    time.sleep(0.3)
                    return True

            # 查找主按钮
            primary_btns = dialog.locator(".el-button--primary, .ant-btn-primary").all()
            for btn in primary_btns:
                if btn.is_visible():
                    btn_text = btn.inner_text().strip()
                    if btn_text and "取消" not in btn_text and "关闭" not in btn_text:
                        btn.click()
                        time.sleep(0.3)
                        return True

            return False

        except Exception as e:
            logger.error(f"确认弹窗失败: {e}")
            return False

    def cancel_dialog(self, dialog: Locator = None) -> bool:
        """
        取消弹窗（点击取消/关闭按钮）

        Args:
            dialog: 弹窗元素，None则使用当前弹窗

        Returns:
            是否取消成功
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return False

        try:
            # 查找取消按钮
            cancel_texts = ["取消", "关闭", "否", "No", "Cancel", "Close"]

            for text in cancel_texts:
                cancel_btn = dialog.locator(f"button:has-text('{text}')").first
                if cancel_btn.count() > 0 and cancel_btn.is_visible():
                    cancel_btn.click()
                    time.sleep(0.3)
                    return True

            # 查找次要按钮
            default_btns = dialog.locator(".el-button--default, .ant-btn-default").all()
            for btn in default_btns:
                if btn.is_visible():
                    btn_text = btn.inner_text().strip()
                    if btn_text and "确定" not in btn_text and "确认" not in btn_text:
                        btn.click()
                        time.sleep(0.3)
                        return True

            return False

        except Exception as e:
            logger.error(f"取消弹窗失败: {e}")
            return False

    def get_dialog_content(self, dialog: Locator = None) -> Optional[str]:
        """
        获取弹窗内容

        Args:
            dialog: 弹窗元素，None则使用当前弹窗

        Returns:
            内容文本或None
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return None

        try:
            # 查找内容区域
            content_selectors = [
                ".el-dialog__body",
                ".el-drawer__body",
                ".vxe-modal--body",
                ".ant-modal-body",
                ".dialog-content",
                ".content",
            ]

            for selector in content_selectors:
                content_el = dialog.locator(selector).first
                if content_el.count() > 0 and content_el.is_visible():
                    return content_el.inner_text().strip()

            # 如果找不到特定内容区域，返回整个弹窗的文本
            return dialog.inner_text().strip()

        except Exception as e:
            logger.debug(f"获取弹窗内容失败: {e}")
            return None

    def is_confirm_dialog(self, dialog: Locator = None) -> bool:
        """
        检查是否是确认对话框

        Args:
            dialog: 弹窗元素，None则使用当前弹窗

        Returns:
            是否是确认对话框
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return False

        try:
            # 检查是否有确认按钮文本
            dialog_text = dialog.inner_text().strip()
            confirm_keywords = ["确定", "确认", "是", "Yes", "OK", "Confirm"]

            for keyword in confirm_keywords:
                if keyword in dialog_text:
                    return True

            return False

        except Exception as e:
            logger.debug(f"检查确认对话框失败: {e}")
            return False

    def handle_alert_dialog(self, action: str = "accept",
                            expected_text: str = None) -> Tuple[bool, Optional[str]]:
        """
        处理浏览器alert对话框

        Args:
            action: 操作 ("accept" 或 "dismiss")
            expected_text: 期望的对话框文本

        Returns:
            (是否处理成功, 实际对话框文本)
        """
        try:
            dialog_text = None

            def handle_dialog(dialog):
                nonlocal dialog_text
                dialog_text = dialog.message

                if expected_text and expected_text not in dialog_text:
                    dialog.dismiss()
                    return

                if action == "accept":
                    dialog.accept()
                else:
                    dialog.dismiss()

            # 监听对话框事件
            self.page.once("dialog", handle_dialog)

            # 等待对话框出现
            time.sleep(0.5)

            return True, dialog_text

        except Exception as e:
            logger.error(f"处理alert对话框失败: {e}")
            return False, None

    def wait_for_dialog_close(self, dialog: Locator = None,
                              timeout: int = 5000) -> bool:
        """
        等待弹窗关闭

        Args:
            dialog: 弹窗元素，None则等待当前弹窗关闭
            timeout: 超时时间（毫秒）

        Returns:
            是否关闭
        """
        try:
            if dialog is None:
                # 等待所有弹窗消失
                self.page.wait_for_selector(
                    ".el-dialog:visible, .el-drawer:visible, .vxe-modal--box:visible",
                    state="hidden",
                    timeout=timeout
                )
                return True
            else:
                # 等待特定弹窗消失
                start_time = time.time()
                while time.time() - start_time < timeout / 1000:
                    if not dialog.is_visible():
                        return True
                    time.sleep(0.1)
                return False

        except Exception as e:
            logger.debug(f"等待弹窗关闭失败: {e}")
            return True  # 如果等待失败，认为弹窗已关闭

    def resize_dialog(self, width: int = None, height: int = None,
                      dialog: Locator = None) -> bool:
        """
        调整弹窗大小

        Args:
            width: 宽度
            height: 高度
            dialog: 弹窗元素

        Returns:
            是否调整成功
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return False

        try:
            # 通过JavaScript调整大小
            script = """
            (dialog, width, height) => {
                if (width) {
                    dialog.style.width = width + 'px';
                }
                if (height) {
                    dialog.style.height = height + 'px';
                }
                return true;
            }
            """

            self.page.evaluate(script, dialog, width, height)
            time.sleep(0.1)
            return True

        except Exception as e:
            logger.error(f"调整弹窗大小失败: {e}")
            return False

    def move_dialog(self, x: int = None, y: int = None,
                    dialog: Locator = None) -> bool:
        """
        移动弹窗位置

        Args:
            x: X坐标
            y: Y坐标
            dialog: 弹窗元素

        Returns:
            是否移动成功
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return False

        try:
            # 通过JavaScript移动位置
            script = """
            (dialog, x, y) => {
                if (x !== undefined) {
                    dialog.style.left = x + 'px';
                }
                if (y !== undefined) {
                    dialog.style.top = y + 'px';
                }
                return true;
            }
            """

            self.page.evaluate(script, dialog, x, y)
            time.sleep(0.1)
            return True

        except Exception as e:
            logger.error(f"移动弹窗位置失败: {e}")
            return False

    def get_dialog_position(self, dialog: Locator = None) -> Dict[str, int]:
        """
        获取弹窗位置

        Args:
            dialog: 弹窗元素

        Returns:
            位置字典 {left, top, width, height}
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return {}

        try:
            position = dialog.bounding_box()
            if position:
                return {
                    "left": int(position["x"]),
                    "top": int(position["y"]),
                    "width": int(position["width"]),
                    "height": int(position["height"]),
                }
            return {}

        except Exception as e:
            logger.debug(f"获取弹窗位置失败: {e}")
            return {}

    def take_dialog_screenshot(self, filename: str = None,
                               dialog: Locator = None) -> Optional[str]:
        """
        弹窗截图

        Args:
            filename: 文件名
            dialog: 弹窗元素

        Returns:
            截图文件路径或None
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return None

        try:
            import time
            from pathlib import Path
            from config.settings import settings

            screenshot_dir = settings.SCREENSHOTS_DIR
            screenshot_dir.mkdir(parents=True, exist_ok=True)

            if filename is None:
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                title = self.get_dialog_title(dialog) or "dialog"
                # 移除非法字符
                title = "".join(c for c in title if c.isalnum() or c in (' ', '_')).rstrip()
                filename = f"dialog_{title}_{timestamp}.png"

            screenshot_path = screenshot_dir / filename

            # 截取弹窗区域
            bounding_box = dialog.bounding_box()
            if bounding_box:
                self.page.screenshot(
                    path=str(screenshot_path),
                    clip=bounding_box
                )
            else:
                dialog.screenshot(path=str(screenshot_path))

            logger.info(f"弹窗截图: {screenshot_path}")
            return str(screenshot_path)

        except Exception as e:
            logger.error(f"弹窗截图失败: {e}")
            return None

    def fill_dialog_form(self, form_data: Dict[str, Any],
                         dialog: Locator = None) -> Dict[str, Any]:
        """
        填充弹窗表单

        Args:
            form_data: 表单数据
            dialog: 弹窗元素

        Returns:
            实际填充的数据
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return {}

        try:
            from utils.ui.form_utils import create_form_utils
            form_utils = create_form_utils(self.page, self.finder)

            return form_utils.fill_form_by_labels(form_data, dialog)

        except Exception as e:
            logger.error(f"填充弹窗表单失败: {e}")
            return {}

    def get_dialog_form_data(self, dialog: Locator = None) -> Dict[str, Any]:
        """
        获取弹窗表单数据

        Args:
            dialog: 弹窗元素

        Returns:
            表单数据
        """
        if dialog is None:
            dialog = self.get_current_dialog()
            if not dialog:
                return {}

        try:
            from utils.ui.form_utils import create_form_utils
            form_utils = create_form_utils(self.page, self.finder)

            return form_utils.get_form_values(dialog)

        except Exception as e:
            logger.error(f"获取弹窗表单数据失败: {e}")
            return {}


# 创建弹窗工具的快捷函数
def create_dialog_utils(page: Page, finder: ElementFinder) -> DialogUtils:
    """
    创建弹窗工具

    Args:
        page: Playwright页面对象
        finder: 元素查找器

    Returns:
        弹窗工具实例
    """
    return DialogUtils(page, finder)