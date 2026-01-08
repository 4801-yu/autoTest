"""通知提示断言适配层。"""
from typing import Optional

from utils.element.element_finder import ElementFinder
from utils.element.wait_strategies import WaitManager


class NotificationAsserts:
    """通知提示断言适配层。"""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.waiter = WaitManager(page)

    def assert_success(self, msg: Optional[str] = None) -> None:
        """断言成功提示。"""
        # TODO: 等待 DOM 接入后实现成功提示断言
        pass

    def assert_error(self, msg: Optional[str] = None) -> None:
        """断言错误提示。"""
        # TODO: 等待 DOM 接入后实现错误提示断言
        pass
