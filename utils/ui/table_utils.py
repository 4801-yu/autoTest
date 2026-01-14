"""
模块职责:
    TableUtils 是表格语义中心，统一 vxe/非vxe 表格列解析、按列名取值与行操作。

典型使用方式:
    table = TableUtils(page, finder, waiter, probe, report)
    rows = table.get_rows()

常见失败原因与排查:
    - 表头和数据列错位（检查列解析逻辑）
    - 表格未渲染完成（使用 Waiter.table_ready）
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from playwright.sync_api import Locator, Page

from utils.helpers import AssertionFailedError, ElementNotFoundError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.waiter import Waiter

logger = get_logger("TableUtils")


@dataclass(frozen=True)
class ColumnMeta:
    """表格列元信息。"""

    name: str
    index: int
    key: Optional[str] = None


class TableUtils:
    """
    表格语义中心。
    """

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: Waiter,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化 TableUtils。

        Args:
            page: Playwright Page 实例。
            finder: ElementFinder。
            waiter: Waiter。
            probe: CapabilityProbe。
            report: ReportContext。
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
        self.waiter.table_ready()
        columns = self._collect_columns()
        if self.report:
            self.report.add_table_snapshot([c.name for c in columns], [])
        return columns

    def get_rows(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        获取表格行数据，按列名取值。

        Args:
            limit: 限制行数。

        Returns:
            行字典列表。
        """
        columns = self.get_columns()
        rows = self._body_rows()
        data: List[Dict[str, Any]] = []
        count = rows.count()
        if limit is not None:
            count = min(count, limit)
        for row_idx in range(count):
            row = rows.nth(row_idx)
            cells = self._data_cells(row)
            if any(col.key is None for col in columns):
                self._ensure_cell_alignment(columns, cells, row_idx)
            row_data: Dict[str, Any] = {}
            for col in columns:
                cell = self._cell_by_column(row, cells, col)
                value = (cell.text_content() or "").strip()
                row_data[col.name] = value
            data.append(row_data)
        if self.report:
            preview = data[:3]
            self.report.add_table_snapshot([c.name for c in columns], preview)
        return data

    def first_row(self) -> Dict[str, Any]:
        """返回首行数据。"""
        rows = self.get_rows(limit=1)
        return rows[0] if rows else {}

    def find_row(self, match: Dict[str, Any]) -> Optional[int]:
        """
        根据列名匹配行。

        Args:
            match: 需要匹配的列名->值。

        Returns:
            行索引或 None。
        """
        rows = self.get_rows()
        for idx, row in enumerate(rows):
            if all(row.get(key) == value for key, value in match.items()):
                if self.report:
                    self.report.add_step("table.find_row", {"match": match, "index": idx})
                return idx
        if self.report:
            self.report.add_step("table.find_row", {"match": match, "index": None})
        return None

    def click_row(self, index: int) -> None:
        """
        点击行。

        Args:
            index: 行索引。
        """
        row = self._body_rows().nth(index)
        if row.count() == 0:
            raise ElementNotFoundError(
                f"未找到表格行: {index}",
                code="TABLE_ROW_NOT_FOUND",
                context={"index": index},
                url=self.page.url,
            )
        row.click()

    def click_action_in_row(self, index: int, action_text: str) -> None:
        """
        点击行内按钮。

        Args:
            index: 行索引。
            action_text: 按钮文本。
        """
        row = self._body_rows().nth(index)
        button = row.locator(
            f"xpath=.//button[.//span[normalize-space()='{action_text}'] or normalize-space()='{action_text}']"
        )
        if button.count() == 0:
            raise ElementNotFoundError(
                f"未找到行内按钮: {action_text}",
                code="ROW_ACTION_NOT_FOUND",
                context={"index": index, "action_text": action_text},
                url=self.page.url,
            )
        button.first.click()

    def assert_row_equals(self, index: int, expected: Dict[str, Any]) -> None:
        """
        断言行数据与期望一致。

        Args:
            index: 行索引。
            expected: 期望数据。

        Raises:
            AssertionFailedError: 断言失败。
        """
        row = self.get_rows(limit=index + 1)
        if index >= len(row):
            raise AssertionFailedError(
                f"表格行索引越界: {index}",
                code="TABLE_ROW_OUT_OF_RANGE",
                context={"index": index},
                url=self.page.url,
            )
        actual = row[index]
        for key, value in expected.items():
            if actual.get(key) != value:
                raise AssertionFailedError(
                    f"表格行断言失败: {key}",
                    code="TABLE_ASSERT_FAILED",
                    context={"expected": expected, "actual": actual},
                    url=self.page.url,
                )

    def _header_cells(self) -> Locator:
        """定位表头单元格。"""
        if self.probe.is_vxe_table():
            return self.page.locator(".vxe-table--header-wrapper th")
        return self.page.locator(
            ".el-table__header-wrapper th, .ant-table-thead th, table thead th"
        )

    def _body_rows(self) -> Locator:
        """定位表格行。"""
        if self.probe.is_vxe_table():
            return self.page.locator(".vxe-table--body-wrapper tbody tr")
        return self.page.locator(
            ".el-table__body-wrapper tbody tr, .ant-table-tbody tr, table tbody tr"
        )

    def _collect_columns(self) -> List[ColumnMeta]:
        """
        解析表头列并输出稳定的列元信息。

        Returns:
            ColumnMeta 列表。
        """
        headers = self._header_cells()
        columns: List[ColumnMeta] = []
        for idx in range(headers.count()):
            cell = headers.nth(idx)
            raw_text = (cell.text_content() or "").strip()
            label = self._normalize_header(raw_text)
            key = self._extract_column_key(cell)
            if self._is_utility_column(cell, label):
                continue
            if not label:
                label = f"COL_{len(columns)}"
            columns.append(ColumnMeta(name=label, index=len(columns), key=key))
        return columns

    def _normalize_header(self, text: str) -> str:
        """规范化表头文本，压缩空白。"""
        return " ".join(text.split()).strip()

    def _extract_column_key(self, cell: Locator) -> Optional[str]:
        """
        提取表头与数据列可共享的 key，用于稳定绑定。

        Returns:
            key 字符串或 None。
        """
        candidates = ["data-colid", "colid", "data-field", "field", "data-column-id"]
        for attr in candidates:
            value = cell.get_attribute(attr)
            if value:
                return value.strip()
        return None

    def _is_utility_column(self, cell: Locator, label: str) -> bool:
        """
        判断是否为选择/序号等辅助列。

        Args:
            cell: 表头单元格。
            label: 规范化后的表头文本。
        """
        class_name = (cell.get_attribute("class") or "").lower()
        utility_tokens = [
            "col--checkbox",
            "col--seq",
            "col--radio",
            "selection",
            "checkbox",
            "index",
            "ant-table-selection-column",
        ]
        if any(token in class_name for token in utility_tokens):
            return True
        return label == ""

    def _data_cells(self, row: Locator) -> List[Locator]:
        """
        获取行内可用的数据单元格列表（已剔除选择/序号列）。

        Args:
            row: 行 Locator。

        Returns:
            Locator 列表。
        """
        cells = row.locator("td, .vxe-body--column")
        data_cells: List[Locator] = []
        for idx in range(cells.count()):
            cell = cells.nth(idx)
            class_name = (cell.get_attribute("class") or "").lower()
            if any(
                token in class_name
                for token in ["col--checkbox", "col--seq", "col--radio", "selection", "checkbox", "index"]
            ):
                continue
            data_cells.append(cell)
        return data_cells

    def _cell_by_column(self, row: Locator, cells: List[Locator], column: ColumnMeta) -> Locator:
        """
        根据 ColumnMeta 获取对应单元格。

        Args:
            row: 行 Locator。
            cells: 过滤后的数据单元格列表。
            column: 列元信息。

        Returns:
            单元格 Locator。
        """
        if column.key:
            cell = self._cell_by_key(row, column.key)
            if cell:
                return cell
            raise AssertionFailedError(
                f"表格列 key 未匹配到数据单元格: {column.key}",
                code="TABLE_COLUMN_KEY_MISMATCH",
                context={"column": column.name, "key": column.key},
                url=self.page.url,
            )
        return cells[column.index]

    def _cell_by_key(self, row: Locator, key: str) -> Optional[Locator]:
        """
        在行内使用 key 定位单元格。

        Args:
            row: 行 Locator。
            key: 列 key。

        Returns:
            单元格 Locator 或 None。
        """
        selector = (
            f"[data-colid='{key}'], [colid='{key}'], [data-field='{key}'], "
            f"[field='{key}'], [data-column-id='{key}']"
        )
        cell = row.locator(selector)
        if cell.count() > 0:
            return cell.first
        return None

    def _ensure_cell_alignment(
        self, columns: List[ColumnMeta], cells: List[Locator], row_idx: int
    ) -> None:
        """
        校验表头与数据单元格数量一致，避免错位。

        Args:
            columns: 列元信息列表。
            cells: 行内数据单元格列表。
            row_idx: 行索引。

        Raises:
            AssertionFailedError: 数量不一致导致潜在错位。
        """
        if len(cells) != len(columns):
            raise AssertionFailedError(
                "表头列数与行单元格数量不一致，可能导致错位",
                code="TABLE_COLUMN_MISMATCH",
                context={
                    "columns": [col.name for col in columns],
                    "column_count": len(columns),
                    "cell_count": len(cells),
                    "row_index": row_idx,
                },
                url=self.page.url,
            )
