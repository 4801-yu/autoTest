"""Select input adapter."""

from utils.element.element_finder import ElementFinder
from utils.ui.form_utils import FormUtils


class SelectInput:
    """Select input adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.form_utils = FormUtils(page, finder)

    def fill(self, value):
        """Select a value."""
        # TODO: adapt to select input fill
        pass

    def clear(self):
        """Clear the selection."""
        # TODO: adapt to select input clear
        pass

    def assert_visible(self):
        """Assert select is visible."""
        # TODO: adapt to visibility assertion
        pass
