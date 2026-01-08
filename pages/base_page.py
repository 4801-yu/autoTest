"""页面对象基类骨架。"""


class BasePage:
    """基础页面对象。"""

    def __init__(self, page, finder, actions):
        self.page = page
        self.finder = finder
        self.actions = actions

    def wait_loaded(self) -> None:
        """等待页面加载完成。"""
        # TODO: 等待 DOM 接入
        pass
