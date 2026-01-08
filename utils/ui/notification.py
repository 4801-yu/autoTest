"""UI 通知断言适配层。"""

from utils.ui.dialog_utils import DialogUtils


class NotificationAsserts:
    """通知断言适配层。"""

    def __init__(self, dialog_utils: DialogUtils):
        self.dialog_utils = dialog_utils

    def assert_success(self, msg: str | None = None) -> None:
        """断言成功通知。"""
        # TODO: 等待 DOM 接入
        pass

    def assert_error(self, msg: str | None = None) -> None:
        """断言失败通知。"""
        # TODO: 等待 DOM 接入
        pass
