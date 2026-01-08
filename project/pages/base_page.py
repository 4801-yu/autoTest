"""Base page skeleton."""

from utils.element.element_actions import ElementActions
from utils.element.element_finder import ElementFinder


class BasePage:
    """Base page adapter layer."""

    def __init__(self, page, finder: ElementFinder, actions: ElementActions):
        self.page = page
        self.finder = finder
        self.actions = actions

    def open(self, route: str):
        """Open the page by route."""
        # TODO: implement page navigation
        pass
