from __future__ import annotations

from typing import Dict, Optional
from playwright.sync_api import Page, Locator


class TableView:
    """
    vxe-table 关键结构：tr.vxe-body--row 行，td.x-cell__<field> 单元格类名、span.vxe-cell--title 表头文本、行内按钮带 data-test="/quality/.../edit"
    """
    def __init__(self, page: Page):
        self.page = page

    def root(self) -> Locator:
        return self.page.locator("div.vxe-table").first

    def wait_loaded(self, timeout: int = 10000) -> None:
        # vxe 常见 loading：.vxe-loading / 或遮罩层；此处做宽松等待：表体至少出现/稳定
        r = self.root()
        r.wait_for(state="visible", timeout=timeout)
        self.page.wait_for_timeout(200)  # 给一次微小稳定时间

    def body_rows(self) -> Locator:
        return self.root().locator("tr.vxe-body--row")

    def first_row(self) -> Locator:
        self.wait_loaded()
        row = self.body_rows().first
        row.wait_for(state="visible", timeout=8000)
        return row

    def first_row_text(self) -> str:
        return (self.first_row().text_content() or "").strip()

    def click_row_action_by_data_test(self, row: Locator, data_test: str) -> None:
        """
        通过 data-test 点击操作按钮（最稳定）。
        示例：data-test="/quality/recheck/fnOrderData/edit"
        """
        btn = row.locator(f"[data-test='{data_test}']").first
        assert btn.count() > 0, f"行内未找到 data-test={data_test} 的按钮"
        btn.click()

    def assert_first_row_contains(self, expected: Dict[str, str]) -> None:
        """
        expected 的 key 可以是“表头中文”或“字段 class 后缀（x-cell__xxx）”。
        优先尝试按 class（x-cell__字段）取值，取不到再退化为整行文本包含。
        """
        row = self.first_row()

        for k, v in expected.items():
            # 1) 作为字段后缀
            cell = row.locator(f"td.x-cell__{k}").first
            if cell.count() > 0:
                actual = (cell.text_content() or "").strip()
                assert v in actual, f"首行字段 {k} 期望包含 {v}，实际：{actual}"
                continue

            # 2) 退化：整行包含
            row_text = (row.text_content() or "").strip()
            assert v in row_text, f"首行期望包含 {v}，实际行：{row_text}"
