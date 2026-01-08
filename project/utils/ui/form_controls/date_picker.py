"""Date picker adapter."""

from utils.element.element_finder import ElementFinder
from utils.ui.form_utils import FormUtils


class DatePickerInput:
    """Date picker adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.form_utils = FormUtils(page, finder)

    def fill(self, value):
        """Fill the date picker."""
        # TODO: adapt to date picker fill
        pass

    def clear(self):
        """Clear the date picker."""
        # TODO: adapt to date picker clear
        pass

    def assert_visible(self):
        """Assert date picker is visible."""
        # TODO: adapt to visibility assertion
        pass
