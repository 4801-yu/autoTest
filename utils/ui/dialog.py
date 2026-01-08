"""UI 弹窗视图适配层。"""

from utils.ui.dialog_utils import DialogUtils


class DialogView:
    """弹窗视图适配层。"""

    def __init__(self, dialog_utils: DialogUtils):
        self.dialog_utils = dialog_utils

    def submit(self, expect_success: bool = True) -> None:
        """提交弹窗。"""
        # TODO: 等待 DOM 接入
        pass

    def cancel(self) -> None:
        """取消弹窗。"""
        # TODO: 等待 DOM 接入
        pass

    def close(self) -> None:
        """关闭弹窗。"""
        # TODO: 等待 DOM 接入
        pass
