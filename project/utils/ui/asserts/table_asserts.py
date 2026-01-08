"""Table assertion adapter."""

from utils.element.element_finder import ElementFinder
from utils.ui.table_utils import TableUtils


class TableAsserts:
    """Table assertion adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.table_utils = TableUtils(page, finder)

    def assert_row_present(self, criteria: dict):
        """Assert a row exists by criteria."""
        # TODO: adapt to table row presence assertion
        pass

    def assert_row_values(self, criteria: dict, expected: dict):
        """Assert row matches expected values."""
        # TODO: adapt to table row values assertion
        pass
