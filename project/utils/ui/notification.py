"""Notification assertion adapter."""

from utils.element.element_finder import ElementFinder


class NotificationAsserts:
    """Notification assert adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder

    def assert_success(self, msg: str | None):
        """Assert success notification message."""
        # TODO: adapt to success message assertion
        pass

    def assert_error(self, msg: str | None):
        """Assert error notification message."""
        # TODO: adapt to error message assertion
        pass
