"""弹窗视图适配层。"""

from utils.ui.dialog_utils import DialogUtils
from utils.element.element_finder import ElementFinder


class DialogView:
    """弹窗视图适配层。"""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self._dialog_utils = DialogUtils(page, finder)

    def submit(self, expect_success: bool = True) -> None:
        """提交弹窗。"""
        # TODO: 等待 DOM 接入后实现弹窗提交逻辑
        pass

    def cancel(self) -> None:
        """取消弹窗。"""
        # TODO: 等待 DOM 接入后实现弹窗取消逻辑
        pass

    def close(self) -> None:
        """关闭弹窗。"""
        # TODO: 等待 DOM 接入后实现弹窗关闭逻辑
        pass
