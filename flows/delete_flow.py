from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from playwright.sync_api import Page

from utils.ui.table import TableView
from utils.ui.message_box import MessageBox


@dataclass
class DeleteCase:
    row_action_data_test: str  # 如 "/quality/recheck/fnOrderData/delete"
    confirm: bool = False


class DeleteFlow:
    def __init__(self, page: Page):
        self.page = page
        self.table = TableView(page)
        self.mbox = MessageBox(page)

    def run(self, case: DeleteCase) -> None:
        row = self.table.first_row()
        self.table.click_row_action_by_data_test(row, case.row_action_data_test)

        # 删除确认框
        self.mbox.wait_visible(timeout=8000)
        if case.confirm:
            self.mbox.click_confirm()
        else:
            self.mbox.click_cancel()
