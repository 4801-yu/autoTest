"""
模块职责:
- 表格语义中心：统一 vxe/非 vxe 表格列解析、行定位与断言。

典型使用方式:
    table = TableUtils(page, finder, waiter, probe)
    rows = table.get_rows()
    table.assert_row_equals(0, {"名称": "示例"})

常见失败原因与排查:
- 表头与数据错位: 检查表格 DOM 结构是否完整渲染。
- 行数据为空: 使用 waiter.table_ready 进行等待。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from playwright.sync_api import Page, Locator

from utils.helpers import AssertionFailedError, ActionFailedError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.waiter import Waiter

logger = get_logger("TableUtils")


@dataclass
class ColumnMeta:
    """表头元信息。"""

    title: str
    index: int


class TableUtils:
    """表格语义中心：按列名取值、行定位与断言。"""

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: Waiter,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化表格工具。

        Args:
            page: Playwright 页面对象。
            finder: 定位中心。
            waiter: 等待中心。
            probe: 能力探测器。
            report: 报告上下文。
        """
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.probe = probe
        self.report = report

    def get_columns(self) -> List[ColumnMeta]:
        """
        获取表头列信息。

        Returns:
            ColumnMeta 列表。
        """
        header_cells = self._header_cells()
        columns = [ColumnMeta(title=cell.inner_text().strip(), index=i) for i, cell in enumerate(header_cells)]
        if self.report:
            self.report.add_table_snapshot([c.title for c in columns], [])
        return columns

    def get_rows(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        获取表格行数据（按列名取值）。

        Args:
            limit: 限制行数。

        Returns:
            行数据列表。
        """
        columns = self.get_columns()
        rows = []
        for row in self._body_rows():
            cells = row.locator("td, .vxe-body--column").all()
            row_dict: Dict[str, Any] = {}
            for col in columns:
                if col.index < len(cells):
                    row_dict[col.title] = cells[col.index].inner_text().strip()
            rows.append(row_dict)
            if limit and len(rows) >= limit:
                break
        if self.report:
            self.report.add_table_snapshot([c.title for c in columns], rows[:3])
        return rows

    def first_row(self) -> Dict[str, Any]:
        """获取第一行数据。"""
        rows = self.get_rows(limit=1)
        return rows[0] if rows else {}

    def find_row(self, match: Dict[str, Any]) -> Optional[int]:
        """
        根据列名匹配行。

        Args:
            match: 匹配条件。

        Returns:
            行索引或 None。
        """
        rows = self.get_rows()
        for index, row in enumerate(rows):
            if all(str(row.get(k, "")) == str(v) for k, v in match.items()):
                return index
        return None

    def click_row(self, index: int) -> None:
        """
        点击指定行。

        Args:
            index: 行索引。
        """
        rows = self._body_rows()
        if index >= len(rows):
            raise ActionFailedError(
                f"行索引超出范围: {index}",
                code="TABLE_ROW_NOT_FOUND",
                context={
                    "selector": None,
                    "root_hint": "table",
                    "count": len(rows),
                    "is_visible": True,
                    "is_enabled": True,
                    "bbox": None,
                    "computed_style": None,
                    "page_url": self.page.url,
                    "last_step": "table.click_row",
                },
                url=self.page.url,
            )
        rows[index].click()

    def click_action_in_row(self, index: int, action_text: str) -> None:
        """
        点击行内按钮。

        Args:
            index: 行索引。
            action_text: 操作按钮文本。
        """
        rows = self._body_rows()
        if index >= len(rows):
            raise ActionFailedError(
                f"行索引超出范围: {index}",
                code="TABLE_ROW_NOT_FOUND",
                context={
                    "selector": action_text,
                    "root_hint": "table",
                    "count": len(rows),
                    "is_visible": True,
                    "is_enabled": True,
                    "bbox": None,
                    "computed_style": None,
                    "page_url": self.page.url,
                    "last_step": "table.click_action",
                },
                url=self.page.url,
            )
        button = rows[index].locator("button").filter(has_text=action_text).first
        if button.count() == 0:
            raise ActionFailedError(
                f"未找到行内按钮: {action_text}",
                code="TABLE_ACTION_NOT_FOUND",
                context={
                    "selector": action_text,
                    "root_hint": "table",
                    "count": 0,
                    "is_visible": rows[index].is_visible(),
                    "is_enabled": rows[index].is_enabled(),
                    "bbox": rows[index].bounding_box(),
                    "computed_style": None,
                    "page_url": self.page.url,
                    "last_step": "table.click_action",
                },
                url=self.page.url,
            )
        button.click()

    def assert_row_equals(self, index: int, expected: Dict[str, Any]) -> None:
        """
        断言行数据匹配。

        Args:
            index: 行索引。
            expected: 期望数据。

        Raises:
            AssertionFailedError: 断言失败。
        """
        rows = self.get_rows()
        if index >= len(rows):
            raise AssertionFailedError(
                f"断言失败，行索引超出范围: {index}",
                code="TABLE_ASSERT_FAILED",
                context={
                    "selector": None,
                    "root_hint": "table",
                    "count": len(rows),
                    "is_visible": True,
                    "is_enabled": True,
                    "bbox": None,
                    "computed_style": None,
                    "page_url": self.page.url,
                    "last_step": "table.assert_row_equals",
                },
                url=self.page.url,
            )
        row = rows[index]
        for key, value in expected.items():
            if str(row.get(key, "")) != str(value):
                raise AssertionFailedError(
                    f"断言失败: {key} 期望 {value} 实际 {row.get(key)}",
                    code="TABLE_ASSERT_FAILED",
                    context={
                        "selector": key,
                        "root_hint": "table",
                        "count": len(rows),
                        "is_visible": True,
                        "is_enabled": True,
                        "bbox": None,
                        "computed_style": None,
                        "page_url": self.page.url,
                        "last_step": "table.assert_row_equals",
                    },
                    url=self.page.url,
                )

    def _header_cells(self) -> List[Locator]:
        """获取表头单元格。"""
        if self.probe.is_vxe_table():
            return self.page.locator(".vxe-table--header .vxe-header--column").all()
        return self.page.locator(".el-table__header-wrapper th").all()

    def _body_rows(self) -> List[Locator]:
        """获取表体行。"""
        if self.probe.is_vxe_table():
            return self.page.locator(".vxe-table--body-wrapper .vxe-body--row").all()
        return self.page.locator(".el-table__body-wrapper tbody tr").all()


__all__ = ["TableUtils", "ColumnMeta"]
