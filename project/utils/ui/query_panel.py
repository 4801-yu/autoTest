"""Query panel adapter."""

from utils.element.element_actions import ElementActions
from utils.element.element_finder import ElementFinder
from utils.ui.form_utils import FormUtils


class QueryPanel:
    """Query panel adapter layer."""

    def __init__(self, page, finder: ElementFinder, actions: ElementActions):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.form_utils = FormUtils(page, finder)

    def set_field(self, label: str, value):
        """Set a query field value."""
        # TODO: adapt to FormUtils field fill
        pass

    def submit(self):
        """Submit the query."""
        # TODO: adapt to query submit action
        pass

    def reset(self):
        """Reset the query form."""
        # TODO: adapt to query reset action
        pass

    def wait_for_result(self):
        """Wait for query results to load."""
        # TODO: adapt to wait for result behavior
        pass
