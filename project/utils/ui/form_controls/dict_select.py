"""Dictionary select adapter."""

from utils.element.element_finder import ElementFinder
from utils.ui.form_utils import FormUtils


class DictSelectInput:
    """Dictionary-backed select adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.form_utils = FormUtils(page, finder)

    def fill(self, value):
        """Select a value from dictionary options."""
        # TODO: adapt to dict select fill
        pass

    def clear(self):
        """Clear the selection."""
        # TODO: adapt to dict select clear
        pass

    def assert_visible(self):
        """Assert dict select is visible."""
        # TODO: adapt to visibility assertion
        pass
