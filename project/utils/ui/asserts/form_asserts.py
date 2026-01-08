"""Form assertion adapter."""

from utils.element.element_finder import ElementFinder
from utils.ui.form_utils import FormUtils


class FormAsserts:
    """Form assertion adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.form_utils = FormUtils(page, finder)

    def assert_required(self, label: str):
        """Assert a field is required."""
        # TODO: adapt to required field assertion
        pass

    def assert_value(self, label: str, expected):
        """Assert a field value."""
        # TODO: adapt to field value assertion
        pass
