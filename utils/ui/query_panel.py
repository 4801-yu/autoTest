"""
模块职责:
    QueryPanel 是查询面板语义中心，负责定位查询区域、填充字段与提交/重置。

典型使用方式:
    panel = QueryPanel(page, finder, waiter, form, probe, report)
    panel.set("名称", "示例")
    panel.submit()

常见失败原因与排查:
    - 查询面板根节点识别失败（检查 CapabilityProbe.locate_query_panel_root）
    - 查询按钮文本与预期不一致
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
import re

from playwright.sync_api import Locator, Page

from utils.helpers import ActionFailedError, AssertionFailedError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.form_utils import FormUtils
from utils.ui.table_utils import TableUtils
from utils.ui.asserts.table_asserts import diff_normalized_rows, normalize_table_value
from utils.ui.waiter import Waiter

logger = get_logger("QueryPanel")


class QueryPanel:
    """
    查询面板操作中心。
    """

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: Waiter,
        form: FormUtils,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化 QueryPanel。

        Args:
            page: Playwright Page 实例。
            finder: ElementFinder。
            waiter: Waiter。
            form: FormUtils。
            probe: CapabilityProbe。
            report: ReportContext。
        """
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.form = form
        self.probe = probe
        self.report = report

    def root(self) -> Locator:
        """
        获取查询面板根节点。

        Returns:
            Locator。
        """
        root = self.probe.locate_query_panel_root()
        if root is None:
            raise ActionFailedError(
                "未找到查询面板",
                code="QUERY_PANEL_NOT_FOUND",
                context={},
                url=self.page.url,
            )
        return root

    def ensure_expanded(self) -> None:
        """
        确保查询面板展开（如存在“展开/收起”按钮）。
        """
        root = self.root()
        toggle = root.locator("button:has-text('展开'), button:has-text('更多')")
        if toggle.count() > 0 and toggle.first.is_visible():
            toggle.first.click()

    def set(self, label: str, value: Any) -> Any:
        """
        设置查询字段。

        Args:
            label: 字段标签。
            value: 填充值。

        Returns:
            实际填充值。
        """
        return self.form.fill(self.root(), label, value, strict=False)

    def submit(self, button_text: str = "查询") -> None:
        """
        点击查询按钮。

        Args:
            button_text: 按钮文本。
        """
        button = self.finder.button(button_text, root=self.root())
        button.click()
        if self.report:
            self.report.add_step("query.submit", {"text": button_text})

    def reset(self, button_text: str = "重置") -> None:
        """
        点击重置按钮。

        Args:
            button_text: 按钮文本。
        """
        button = self.finder.button(button_text, root=self.root())
        button.click()
        if self.report:
            self.report.add_step("query.reset", {"text": button_text})

    def get_query_titles(self) -> List[str]:
        """
        获取查询字段标题列表。

        Returns:
            标签列表。
        """
        fields = self.form.extract_fields(self.root())
        return [field.label for field in fields]

    def auto_fill_from_table_sample(
        self,
        table: TableUtils,
        *,
        columns_prefer: Optional[List[str]] = None,
        sample_row_index: int = 0,
    ) -> Dict[str, Any]:
        """
        从表格抽样一行数据自动回填查询字段。

        Args:
            table: TableUtils 实例。
            columns_prefer: 优先列名列表（可选）。
            sample_row_index: 抽样行索引（默认 0）。

        Returns:
            可用于 QueryPanel.set 的 label->value 映射。

        Raises:
            ActionFailedError: 抽样行不存在或无可用列。

        示例:
            fill_map = panel.auto_fill_from_table_sample(table, columns_prefer=["编号", "名称"])
            panel.run_query_and_assert_first_row_matches(fill_map)

        排查点:
            - 表格首行为空或列名与查询字段不一致
            - 列值为空/过长/日期范围导致被过滤
        """
        row = table.get_rows(limit=sample_row_index + 1)
        if sample_row_index >= len(row):
            error = ActionFailedError(
                "表格抽样行不存在",
                code="QUERY_SAMPLE_ROW_NOT_FOUND",
                context={"index": sample_row_index},
                url=self.page.url,
            )
            if self.report:
                self.report.add_error(error)
            raise error
        sample = row[sample_row_index]
        fields = self.form.extract_fields(self.root())
        field_map = {self._normalize_label(field.label): field.label for field in fields}
        selected: Dict[str, Any] = {}
        skipped: List[Dict[str, str]] = []
        prefer = [self._normalize_label(item) for item in (columns_prefer or [])]

        for column_name, value in sample.items():
            normalized = self._normalize_label(column_name)
            if normalized not in field_map:
                skipped.append({"column": column_name, "reason": "not_in_query_fields"})
                continue
            if self._is_utility_column(column_name):
                skipped.append({"column": column_name, "reason": "utility_column"})
                continue
            if value in ("", None):
                skipped.append({"column": column_name, "reason": "empty_value"})
                continue
            if self._is_date_range(value):
                skipped.append({"column": column_name, "reason": "date_range"})
                continue
            selected[field_map[normalized]] = value

        if prefer:
            # 优先项存在时先输出偏好字段，再补充其他字段，避免遗漏有效列。
            ordered: Dict[str, Any] = {}
            for pref in prefer:
                label = field_map.get(pref)
                if label and label in selected:
                    ordered[label] = selected[label]
            for label, value in selected.items():
                if label not in ordered:
                    ordered[label] = value
            selected = ordered

        if not selected:
            error = ActionFailedError(
                "未找到可回填的查询字段",
                code="QUERY_SAMPLE_EMPTY",
                context={"sample": sample, "skipped": skipped},
                url=self.page.url,
            )
            if self.report:
                self.report.add_error(error)
            raise error

        if self.report:
            self.report.add_step(
                "query.auto_fill_from_table_sample",
                {"selected": selected, "skipped": skipped},
            )
        return selected

    def run_query_and_assert_first_row_matches(
        self,
        fill_map: Dict[str, Any],
        *,
        table: Optional[TableUtils] = None,
        submit_text: str = "查询",
        reset_text: str = "重置",
        timeout_ms: int = 30000,
    ) -> None:
        """
        自动填充查询并断言首行结果匹配。

        Args:
            fill_map: label->value 填充值。
            table: 可选外部 TableUtils 实例。
            submit_text: 查询按钮文本。
            reset_text: 重置按钮文本。
            timeout_ms: 等待超时时间。

        Returns:
            None。

        Raises:
            AssertionFailedError: 查询结果与期望不一致。

        示例:
            panel.run_query_and_assert_first_row_matches({"编号": "A001"})

        排查点:
            - 查询条件未生效或按钮文本不一致
            - 表格首行与查询字段格式不一致
        """
        self.ensure_expanded()
        if self._try_reset(reset_text):
            try:
                self.waiter.refresh_complete(timeout_ms=timeout_ms)
            except Exception:
                pass

        table = table or TableUtils(self.page, self.finder, self.waiter, self.probe, self.report)
        for label, value in fill_map.items():
            self.set(label, value)
        self.submit(submit_text)
        self.waiter.refresh_complete(timeout_ms=timeout_ms)
        first_row = table.first_row()
        normalized_expected = {k: normalize_table_value(v) for k, v in fill_map.items()}
        normalized_actual = {k: normalize_table_value(first_row.get(k, "")) for k in fill_map}
        # 使用统一标准化规则对比，减少格式差异导致的误报。
        diff = diff_normalized_rows(normalized_expected, normalized_actual)
        if diff:
            error = AssertionFailedError(
                "查询结果与期望不一致",
                code="QUERY_RESULT_MISMATCH",
                context={"fill_map": fill_map, "first_row": first_row, "normalized_diff": diff},
                url=self.page.url,
            )
            if self.report:
                self.report.add_error(error)
                self.report.add_step(
                    "query.assert_first_row",
                    {"result": "fail", "fill_map": fill_map, "diff": diff},
                )
                self.report.add_table_snapshot(list(first_row.keys()), [first_row])
            raise error
        if self.report:
            self.report.add_step("query.assert_first_row", {"result": "pass", "fill_map": fill_map})
            self.report.add_table_snapshot(list(first_row.keys()), [first_row])

    def batch_query_field_consistency_check(
        self,
        max_fields: int = 5,
        *,
        table: Optional[TableUtils] = None,
        strategy: Literal["prefer_key_fields", "all_possible"] = "prefer_key_fields",
    ) -> List[Dict[str, Any]]:
        """
        批量字段一致性校验（抽样值回填并验证）。

        Args:
            max_fields: 最大检查字段数。
            table: 可选外部 TableUtils 实例。
            strategy: 字段选择策略。

        Returns:
            检查记录列表，每条包含字段/填充值/结果/错误信息。

        Raises:
            ActionFailedError: 表格或查询字段为空。

        示例:
            records = panel.batch_query_field_consistency_check(max_fields=3)
            assert all(item["passed"] for item in records)

        排查点:
            - 查询字段与表格列名不一致
            - 表格无数据导致无法抽样
        """
        self.ensure_expanded()
        self._try_reset("重置")
        table = table or TableUtils(self.page, self.finder, self.waiter, self.probe, self.report)
        first_row = table.first_row()
        if not first_row:
            error = ActionFailedError(
                "表格无数据，无法抽样",
                code="QUERY_CHECK_NO_TABLE_DATA",
                context={},
                url=self.page.url,
            )
            if self.report:
                self.report.add_error(error)
            raise error
        query_fields = self.form.extract_fields(self.root())
        normalized_fields = {self._normalize_label(field.label): field.label for field in query_fields}
        candidates = []
        for column, value in first_row.items():
            normalized = self._normalize_label(column)
            if normalized not in normalized_fields:
                continue
            if self._is_utility_column(column):
                continue
            if value in ("", None):
                continue
            if self._is_date_range(value):
                continue
            candidates.append((normalized_fields[normalized], value))

        if strategy == "prefer_key_fields":
            # 关键字段优先策略，先验证编码/名称类字段以提升稳定性。
            candidates.sort(key=lambda item: 0 if self._is_key_field(item[0]) else 1)

        if not candidates:
            error = ActionFailedError(
                "未找到可用的查询字段",
                code="QUERY_CHECK_NO_FIELDS",
                context={"fields": [field.label for field in query_fields]},
                url=self.page.url,
            )
            if self.report:
                self.report.add_error(error)
            raise error

        records: List[Dict[str, Any]] = []
        for label, value in candidates[:max_fields]:
            record = {"field": label, "value": value, "passed": False, "error": ""}
            try:
                self.run_query_and_assert_first_row_matches({label: value}, table=table)
                record["passed"] = True
            except AssertionFailedError as exc:
                record["error"] = str(exc)
                if self.report:
                    self.report.add_error(exc)
            records.append(record)

        if self.report:
            self.report.add_step("query.batch_consistency_check", {"records": records})
        return records

    def _try_reset(self, button_text: str = "重置") -> bool:
        if not button_text:
            return False
        try:
            root = self.root()
        except Exception:
            return False
        button = root.locator(
            f"xpath=.//button[.//span[normalize-space()='{button_text}'] or normalize-space()='{button_text}']"
        )
        if button.count() > 0 and button.first.is_visible():
            self.reset(button_text)
            return True
        return False

    def _normalize_label(self, text: str) -> str:
        cleaned = " ".join(str(text).split())
        cleaned = cleaned.replace("*", "").strip()
        cleaned = re.sub(r"[\\s:：]+$", "", cleaned)
        return cleaned.strip().lower()

    def _is_key_field(self, label: str) -> bool:
        keywords = ["编码", "编号", "单号", "名称", "code", "no", "name", "id"]
        return any(keyword.lower() in label.lower() for keyword in keywords)

    def _is_utility_column(self, column: str) -> bool:
        utility_keywords = ["操作", "序号", "选择", "状态", "选项"]
        return any(keyword in column for keyword in utility_keywords)

    def _is_date_range(self, value: Any) -> bool:
        text = str(value)
        # 以包含“至/ - 空格”判断区间格式，避免把区间列作为查询字段。
        return "至" in text or ("-" in text and " " in text)
