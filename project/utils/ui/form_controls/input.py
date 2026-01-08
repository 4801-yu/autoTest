"""Text input adapter."""

from utils.element.element_finder import ElementFinder
from utils.ui.form_utils import FormUtils


class TextInput:
    """Text input adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.form_utils = FormUtils(page, finder)

    def fill(self, value):
        """Fill the input with a value."""
        # TODO: adapt to text input fill
        pass

    def clear(self):
        """Clear the input."""
        # TODO: adapt to text input clear
        pass

    def assert_visible(self):
        """Assert input is visible."""
        # TODO: adapt to visibility assertion
        pass
