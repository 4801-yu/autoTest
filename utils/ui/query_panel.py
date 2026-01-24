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

from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple, Union
import re

from playwright.sync_api import Locator, Page

from config.test_config import test_config
from utils.helpers import ActionFailedError, AssertionFailedError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.form_utils import FieldMeta, FormUtils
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
        self._expanded = False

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
        if self._expanded:
            return
        root = self.root()
        toggle = root.locator("button:has-text('展开'), button:has-text('更多')")
        if toggle.count() > 0 and toggle.first.is_visible():
            toggle.first.click()
        self._expanded = True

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

    def get_query_titles(self) -> List[Dict[str, str]]:
        """
        获取查询字段信息列表（label + control_type）。
        """
        self.ensure_expanded()
        try:
            fields = self.form.extract_fields(self.root())  # List[FieldMeta]
            return [
                {
                    "label": (f.label or "").strip(),
                    "control_type": f.control_type.value,  # ControlType -> str
                }
                for f in fields
                if (f.label or "").strip()
            ]
        except Exception as exc:
            if self.report:
                self.report.add_error(exc)
            labels = [
                (text or "").strip()
                for text in self.root()
                .locator(".el-form-item__label, .ant-form-item-label")
                .all_text_contents()
            ]
            return [{"label": label, "control_type": "unknown"} for label in labels if label]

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
        row = table.get_rows()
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

    def fill_and_assert(
            self,
            query_fields: Sequence[Union[str, Dict[str, Any], FieldMeta]],
            *,
            table: Optional[TableUtils] = None,
            submit_text: str = "查询",
            reset_text: str = "重置",
            timeout_ms: int = 0,
            limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """
        逻辑：
        - 输入 query_fields（字段列表/字段元信息列表）
        - 初始抓取表格数据（仅这些列）
        - 对每个字段：
            1) 取该列所有值
            2) 任取一个非空值 a
            3) 填入查询框并查询
            4) 再取该列所有值
            5) 断言：所有值都包含 a（normalize 后 contains）

        Returns:
            records: 每个字段一条记录（passed/value/rows_checked/error）
        """
        self.ensure_expanded()
        if timeout_ms <= 0:
            timeout_ms = test_config.WAIT.get("query_timeout_ms", 10000)
        table = table or TableUtils(self.page, self.finder, self.waiter, self.probe, self.report)

        # 1) 解析 labels
        labels = self._normalize_query_labels(query_fields)

        if not labels:
            raise ActionFailedError(
                "query_fields 为空",
                code="QUERY_FIELDS_EMPTY",
                context={"query_fields": query_fields},
                url=self.page.url,
            )

        # 2) 初始表格抽样
        missing_records: List[Dict[str, Any]] = []
        try:
            initial_columns = table.get_rows(limit=5, columns=labels, as_columns=True)
        except (ActionFailedError, AssertionFailedError) as exc:
            if exc.code == "TABLE_COLUMN_NOT_FOUND":
                context = exc.context or {}
                wanted = context.get("wanted") or labels
                missing = context.get("missing") or []
                available = context.get("available") or []
                if self.report:
                    self.report.add_step(
                        "查询面板字段和数据列表字段比对",
                        {
                            "wanted": wanted[:10],
                            "missing": missing[:10],
                            "available": available[:10],
                        },
                    )
                for field in missing:
                    missing_records.append(
                        {
                            "field": field,
                            "picked_value": "",
                            "passed": False,
                            "rows_checked": 0,
                            "error": (
                                "列不在表头，已跳过: "
                                f"wanted={wanted[:5]}, missing={missing[:5]}, available={available[:5]}"
                            ),
                        }
                    )
                    if self.report:
                        self.report.add_step(
                            "未进行查询测试的字段",
                            {"field": field, "reason": "column_not_found"},
                        )
                labels = [label for label in labels if label in available]
                if not labels:
                    raise ActionFailedError(
                        "所有字段缺失，无法校验",
                        code="QUERY_FIELDS_ALL_MISSING",
                        context={
                            "wanted": wanted,
                            "missing": missing,
                            "available": available,
                        },
                        url=self.page.url,
                    ) from exc
                initial_columns = table.get_rows(limit=5, columns=labels, as_columns=True)
            else:
                raise ActionFailedError(
                    "初始表格抽样失败（列名可能不在表头或表格无数据）",
                    code="QUERY_INIT_TABLE_SAMPLE_FAILED",
                    context={"labels": labels, "limit": limit, "error": str(exc)},
                    url=self.page.url,
                ) from exc
        except Exception as exc:
            raise ActionFailedError(
                "初始表格抽样失败（列名可能不在表头或表格无数据）",
                code="QUERY_INIT_TABLE_SAMPLE_FAILED",
                context={"labels": labels, "limit": limit, "error": str(exc)},
                url=self.page.url,
            ) from exc

        if not initial_columns:
            raise ActionFailedError(
                "表格无数据，无法执行查询字段一致性校验",
                code="QUERY_INIT_NO_TABLE_DATA",
                context={"labels": labels, "limit": limit},
                url=self.page.url,
            )

        records: List[Dict[str, Any]] = []
        records.extend(missing_records)

        for label in labels:
            record = {
                "field": label,
                "picked_value": "",
                "passed": False,
                "rows_checked": 0,
                "error": "",
            }

            try:
                # 3.1 从初始 rows 里拿该列值（当前页/limit 内）
                if isinstance(initial_columns, dict):
                    column_values = initial_columns.get(label, [])
                else:
                    column_values = initial_columns
                col_values = [normalize_table_value(value) for value in column_values]
                non_empty = [v for v in col_values if v not in ("", None)]

                if not non_empty:
                    # 该列没可用值，跳过但记录原因（不算 hard fail）
                    msg = f"字段列无可用值，跳过校验: {label}"
                    record["error"] = msg
                    records.append(record)
                    if self.report:
                        self.report.add_step("query.field.skip", {"field": label, "reason": "empty_column"})
                    continue

                # 任取一个值 a（取第一个非空即可，最稳定）
                a = non_empty[0]
                record["picked_value"] = a

                # 3.2 重置（避免上一个字段条件残留）
                # if reset_text and self.finder.exists(reset_text, by="text", root=self.root()):
                #     self.reset(reset_text)
                #     self.waiter.refresh_complete(timeout_ms=timeout_ms)

                # 3.3 填入查询框并查询
                self.set(label, a)
                self.submit(submit_text)
                self.waiter.refresh_complete(timeout_ms=timeout_ms)

                # 3.4 再取查询后的结果列
                result_rows = table.get_rows(limit=limit, columns=[label])
                if not result_rows:
                    raise AssertionFailedError(
                        "查询结果为空",
                        code="QUERY_RESULT_EMPTY",
                        context={"field": label, "value": a, "limit": limit},
                        url=self.page.url,
                    )

                result_values = [normalize_table_value(r.get(label, "")) for r in result_rows]
                record["rows_checked"] = len(result_values)

                # 3.5 断言：该列所有值都包含 a
                a_norm = normalize_table_value(a)
                mismatches: List[Dict[str, Any]] = []
                for idx, v in enumerate(result_values):
                    # v 为空也视为不匹配（因为结果应该满足条件）
                    if not a_norm or not v or a_norm not in v:
                        mismatches.append({"row_index": idx, "actual": v})

                if mismatches:
                    preview = mismatches[:3]
                    raise AssertionFailedError(
                        "查询结果列存在不匹配值（contains 校验失败）",
                        code="QUERY_COLUMN_CONTAINS_MISMATCH",
                        context={
                            "field": label,
                            "expected_contains": a,
                            "rows_checked": len(result_values),
                            "mismatch_count": len(mismatches),
                            "mismatch_preview": preview,
                        },
                        url=self.page.url,
                    )

                record["passed"] = True
                records.append(record)

                if self.report:
                    self.report.add_step(
                        "查询后字段验证",
                        {"field": label, "value": a, "result": "pass", "rows_checked": len(result_values),
                         "data": result_values},
                    )
                    # 快照：显示该列（以及前几行）
                    try:
                        headers = list(result_rows[0].keys())
                        self.report.add_table_snapshot(headers, result_rows[:3])
                    except Exception:
                        pass

            except Exception as exc:
                record["error"] = str(exc)
                records.append(record)
                if self.report:
                    self.report.add_error(exc)
                    self.report.add_step(
                        "query.field.assert",
                        {"field": label, "value": record["picked_value"], "result": "fail",
                         "error": record["error"]},
                    )

            finally:
                # 尽量清理：重置一次，避免污染后续字段/后续 CRUD
                try:
                    if reset_text and self.finder.exists(reset_text, by="text", root=self.root()):
                        self.reset(reset_text)
                        self.waiter.refresh_complete(timeout_ms=test_config.WAIT.get("query_reset_timeout_ms", 8000))
                except Exception:
                    pass

        # 总结落地
        if self.report:
            self.report.add_step("查询最终结果总结", {"records": records})

        return records

    def _normalize_query_labels(
            self,
            query_fields: Sequence[Union[str, Dict[str, Any], FieldMeta]],
    ) -> List[str]:
        labels: List[str] = []
        for item in query_fields:
            if isinstance(item, FieldMeta):
                label = (item.label or "").strip()
            elif isinstance(item, str):
                label = item.strip()
            elif isinstance(item, dict):
                label = str(item.get("label", "")).strip()
            else:
                label = str(getattr(item, "label", "")).strip()
            if label:
                labels.append(label)
        return labels

    def batch_query_field_consistency_check(
            self,
            max_fields: int = 5,
            *,
            table: Optional[TableUtils] = None,
            strategy: Literal["prefer_key_fields", "all_possible"] = "prefer_key_fields",
            match_mode: Literal["equals", "contains"] = "contains",
            max_rows: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        批量字段一致性校验：对候选字段逐个回填，并对结果集做逐行匹配校验。
        """
        self.ensure_expanded()
        if self.finder.exists("重置", by="text", root=self.root()):
            self.reset("重置")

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

        candidates: List[Tuple[str, Any]] = []
        for column, value in first_row.items():
            normalized = self._normalize_label(column)
            if normalized not in normalized_fields:
                continue
            if self._is_utility_column(column):
                continue
            if value in ("", None):
                continue
            candidates.append((normalized_fields[normalized], value))

        if strategy == "prefer_key_fields":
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
                self.fill_and_assert({label: value}, table=table, match_mode=match_mode, max_rows=max_rows)
                record["passed"] = True
            except AssertionFailedError as exc:
                record["error"] = str(exc)
                if self.report:
                    self.report.add_error(exc)
            records.append(record)

        if self.report:
            self.report.add_step("query.batch_consistency_check", {"records": records})
        return records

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
