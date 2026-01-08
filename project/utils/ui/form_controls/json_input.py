"""JSON input adapter."""

from utils.element.element_finder import ElementFinder
from utils.ui.form_utils import FormUtils


class JsonInput:
    """JSON input adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.form_utils = FormUtils(page, finder)

    def fill(self, value):
        """Fill the JSON input."""
        # TODO: adapt to JSON input fill
        pass

    def clear(self):
        """Clear the JSON input."""
        # TODO: adapt to JSON input clear
        pass

    def assert_visible(self):
        """Assert JSON input is visible."""
        # TODO: adapt to visibility assertion
        pass
