"""Table view adapter."""

from utils.element.element_finder import ElementFinder
from utils.ui.table_utils import TableUtils


class TableView:
    """Table view adapter layer."""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self.table_utils = TableUtils(page, finder)

    def wait_loaded(self):
        """Wait until the table is loaded."""
        # TODO: adapt to table load wait
        pass

    def first_row(self):
        """Return the first row locator or data."""
        # TODO: adapt to table row retrieval
        pass

    def find_row(self, criteria: dict):
        """Find a row by criteria."""
        # TODO: adapt to table row search
        pass

    def assert_row_contains(self, row, expected: dict):
        """Assert row contains expected values."""
        # TODO: adapt to table assertion logic
        pass
