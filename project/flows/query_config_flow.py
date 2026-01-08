"""Query config flow skeleton."""

from utils.element.element_actions import ElementActions
from utils.element.element_finder import ElementFinder


class QueryConfigFlow:
    """Query config flow adapter layer."""

    def __init__(self, page, finder: ElementFinder, actions: ElementActions):
        self.page = page
        self.finder = finder
        self.actions = actions

    def run(self, case_spec):
        """Run query config flow with given case spec."""
        # TODO: implement query config flow orchestration
        pass
