"""Query flow skeleton."""

from utils.element.element_actions import ElementActions
from utils.element.element_finder import ElementFinder


class QueryFlow:
    """Query flow adapter layer."""

    def __init__(self, page, finder: ElementFinder, actions: ElementActions):
        self.page = page
        self.finder = finder
        self.actions = actions

    def run(self, case_spec):
        """Run query flow with given case spec."""
        # TODO: implement query flow orchestration
        pass
