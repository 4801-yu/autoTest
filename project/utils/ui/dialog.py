"""Dialog adapter."""

from utils.element.element_finder import ElementFinder
from utils.ui.dialog_utils import DialogUtils


class DialogView:
    """Dialog adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.dialog_utils = DialogUtils(page, finder)

    def submit(self, expect_success: bool = True):
        """Submit the dialog."""
        # TODO: adapt to dialog confirm behavior
        pass

    def cancel(self):
        """Cancel the dialog."""
        # TODO: adapt to dialog cancel behavior
        pass

    def close(self):
        """Close the dialog."""
        # TODO: adapt to dialog close behavior
        pass
