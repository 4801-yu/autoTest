from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Any, Optional
from playwright.sync_api import Page

from utils.ui.dialog import DialogView
from utils.ui.notification import NotificationAsserts
from utils.ui.table import TableView

"""
打开新增 → 填表 → 提交 → 若出现 error notification 则记录并抛出；否则等待表格加载并做首行断言
"""


@dataclass
class CreateCase:
    # ✅ 加上这两项
    id: Optional[str] = None
    name: Optional[str] = None

    open_button_text: str = "新增"
    dialog_aria_label: str = "新增"
    submit_text: str = "确定"
    form: Dict[str, Any] = None
    expect_error_contains: Optional[str] = None
    assert_first_row: Dict[str, str] = None


class CreateFlow:
    def __init__(self, page: Page):
        self.page = page
        self.table = TableView(page)
        self.notify = NotificationAsserts(page)

    def run(self, case: CreateCase) -> None:
        # 打开新增
        self.page.locator(f"button.el-button:has-text('{case.open_button_text}')").first.click()

        dialog = DialogView(self.page, title="新增")
        dialog.wait_visible()

        # 填表
        if case.form:
            for label, value in case.form.items():
                dialog.fill_field(label, value)

        # 提交
        dialog.submit(button_text=case.submit_text)

        # 如果期望报错：断言 notification
        if case.expect_error_contains:
            self.notify.assert_error_contains(case.expect_error_contains, timeout=8000)
            return

        # 正常成功：等待表格加载并断言首行
        self.table.wait_loaded(timeout=15000)
        if case.assert_first_row:
            self.table.assert_first_row_contains(case.assert_first_row)
