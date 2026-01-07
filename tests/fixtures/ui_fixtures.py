"""UI fixtures and context helpers."""
from playwright.sync_api import Page
import pytest

from utils.element.element_finder import ElementFinder
from utils.element.element_actions import ElementActions
from utils.ui.form_handler import FormHandler
from utils.ui.form_utils import FormUtils
from utils.ui.dialog_utils import DialogUtils
from utils.ui.table_utils import TableUtils


class UIContext:
    """Aggregate UI helpers for Playwright pages."""

    def __init__(self, page: Page):
        self.page = page
        self.finder = ElementFinder(page)
        self.actions = ElementActions(page, self.finder)
        self.form = FormHandler(page, self.finder)
        self.form_utils = FormUtils(page, self.finder)
        self.dialog = DialogUtils(page, self.finder)
        self.table = TableUtils(page, self.finder)


@pytest.fixture(scope="function")
def ui(page: Page) -> UIContext:
    """Provide a UIContext bound to the current Playwright page."""
    return UIContext(page)
