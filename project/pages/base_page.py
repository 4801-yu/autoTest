"""页面基类骨架。"""


class BasePage:
    """页面基类。"""

    def __init__(self, page, finder, actions):
        self.page = page
        self.finder = finder
        self.actions = actions
