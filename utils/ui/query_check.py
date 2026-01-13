from __future__ import annotations

import random
import re
import time
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from playwright.sync_api import Locator

from utils.logger import get_logger
from utils.ui.query_panel import QueryPanel

logger = get_logger("QueryCheck")


@dataclass
class QueryFieldResult:
    field: str
    control_type: Optional[str]
    sample_value: Optional[str]
    match_type: Optional[str]
    status: str
    reason: str
    rows_before_count: int
    rows_after_count: int


class QueryChecker:
    def __init__(self, base_test):
        self.t = base_test
        self.page = base_test.page
        self.panel = QueryPanel(self.page)

    def run(self, work_id: str) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "expanded": False,
            "query_fields": [],
            "table_columns": [],
            "per_field": [],
            "soft_fails": [],
            "errors": [],
        }

        expanded = self.panel.ensure_expanded()
        result["expanded"] = expanded
        if expanded:
            self.t.wait_for_loading(timeout=8000)

        query_fields = self.panel.get_query_fields()
        result["query_fields"] = query_fields

        table = self.t._table_utils()._find_table()
        if table is None:
            result["errors"].append("Query校验失败：未找到表格")
            return result

        meta = self.t._table_utils().get_column_meta(table)
        table_columns = meta.headers
        result["table_columns"] = table_columns

        for field_name in query_fields:
            per = QueryFieldResult(
                field=field_name,
                control_type=None,
                sample_value=None,
                match_type=None,
                status="SKIP",
                reason="",
                rows_before_count=0,
                rows_after_count=0,
            )

            try:
                if field_name not in table_columns:
                    reason = f"Query字段未在表格列中找到（完全相等映射失败）: {field_name}"
                    result["errors"].append(reason)
                    per.status = "FAIL"
                    per.reason = reason
                    result["per_field"].append(per.__dict__)
                    continue

                rows_before = self._read_table_rows(limit=15)
                per.rows_before_count = len(rows_before)
                candidates = self._collect_candidates(rows_before, field_name)

                if not candidates:
                    reason = f"Query列无可用抽样数据: {field_name}"
                    result["soft_fails"].append(reason)
                    per.status = "SKIP"
                    per.reason = reason
                    result["per_field"].append(per.__dict__)
                    continue

                sample_value = self._pick_sample_value(candidates, work_id, field_name)
                per.sample_value = sample_value

                content = self.panel.get_field_content(field_name)
                control_type = self._detect_control_type(content)
                if not control_type:
                    reason = f"Query字段控件类型无法识别（仅支持input/select/daterange）: {field_name}"
                    result["soft_fails"].append(reason)
                    per.status = "SKIP"
                    per.reason = reason
                    result["per_field"].append(per.__dict__)
                    continue

                per.control_type = control_type
                per.match_type = self._match_type(control_type)

                filled, fill_reason = self._fill_field(content, control_type, sample_value, field_name)
                if not filled:
                    result["soft_fails"].append(fill_reason)
                    per.status = "SKIP"
                    per.reason = fill_reason
                    self._reset_after_field()
                    result["per_field"].append(per.__dict__)
                    continue

                self._submit_query()
                self._wait_for_table_refresh(meta, field_name)

                rows_after = self._read_table_rows(limit=20)
                per.rows_after_count = len(rows_after)
                if not rows_after:
                    reason = (
                        f"Query校验失败：查询后表格无数据，field={field_name}, value={sample_value}"
                    )
                    result["errors"].append(reason)
                    per.status = "FAIL"
                    per.reason = reason
                    self._reset_after_field()
                    result["per_field"].append(per.__dict__)
                    continue

                ok, fail_reason = self._assert_rows(control_type, rows_after, field_name, sample_value)
                if ok:
                    per.status = "PASS"
                else:
                    result["errors"].append(fail_reason)
                    per.status = "FAIL"
                    per.reason = fail_reason

                self._reset_after_field()
                result["per_field"].append(per.__dict__)

            except Exception as exc:
                reason = f"Query字段执行异常: field={field_name}, error={exc}"
                result["errors"].append(reason)
                per.status = "FAIL"
                per.reason = reason
                try:
                    self._reset_after_field()
                except Exception:
                    pass
                result["per_field"].append(per.__dict__)

        return result

    def _read_table_rows(self, limit: int) -> List[Dict[str, str]]:
        rows = self.t._table_utils().get_table_data()
        if not rows:
            return []
        return rows[:limit]

    def _collect_candidates(self, rows: List[Dict[str, str]], field_name: str) -> List[str]:
        candidates: List[str] = []
        for row in rows:
            value = (row.get(field_name) or "").strip()
            if value:
                candidates.append(value)
        return candidates

    def _pick_sample_value(self, candidates: List[str], work_id: str, field_name: str) -> str:
        seed = hash(work_id or "") + hash(field_name)
        rng = random.Random(seed)
        return rng.choice(candidates)

    def _detect_control_type(self, content: Optional[Locator]) -> Optional[str]:
        if content is None:
            return None
        try:
            if (
                content.locator(".el-date-editor--daterange").count() > 0
                and content.locator("input.el-range-input").count() >= 2
            ):
                return "daterange"
            if content.locator(".el-select").count() > 0:
                return "select"
            if content.locator("input:not(.el-range-input)").count() > 0:
                return "input"
        except Exception as exc:
            logger.debug(f"控件类型识别失败: {exc}")
        return None

    def _match_type(self, control_type: str) -> str:
        if control_type == "select":
            return "eq"
        if control_type == "daterange":
            return "in_range"
        return "contains"

    def _fill_field(
        self,
        content: Optional[Locator],
        control_type: str,
        sample_value: str,
        field_name: str,
    ) -> Tuple[bool, str]:
        if content is None:
            return False, f"Query字段未找到表单内容区域: {field_name}"

        if control_type == "input":
            inp = content.locator("input:not(.el-range-input)").first
            if inp.count() == 0:
                return False, f"Query字段未找到输入框: {field_name}"
            inp.click()
            inp.fill("")
            inp.fill(str(sample_value))
            return True, ""

        if control_type == "select":
            wrapper = content.locator(".el-select__wrapper").first
            if wrapper.count() == 0:
                wrapper = content.locator(".el-select").first
            if wrapper.count() == 0:
                return False, f"Query字段未找到下拉框: {field_name}"
            wrapper.click()
            search_input = self.page.locator("input.el-select__input").last
            if search_input.count() > 0 and search_input.is_visible():
                search_input.fill(str(sample_value))
                self.page.wait_for_timeout(200)
            option = self._find_select_option(sample_value)
            if option is None:
                return False, f"Query下拉未找到选项（完全匹配）: field={field_name}, value={sample_value}"
            option.click()
            return True, ""

        if control_type == "daterange":
            parsed = self._parse_date(sample_value)
            if parsed is None:
                return False, f"Query日期解析失败: field={field_name}, value={sample_value}"
            date_str = parsed.strftime("%Y-%m-%d")
            inputs = content.locator("input.el-range-input")
            if inputs.count() < 2:
                return False, f"Query日期范围控件未找到输入框: {field_name}"
            inputs.nth(0).click()
            inputs.nth(0).fill(date_str)
            inputs.nth(1).click()
            inputs.nth(1).fill(date_str)
            return True, ""

        return False, f"Query字段控件类型无法识别（仅支持input/select/daterange）: {field_name}"

    def _find_select_option(self, sample_value: str) -> Optional[Locator]:
        options = self.page.locator(".el-select-dropdown__item, .el-select-dropdown li").all()
        for opt in options:
            try:
                if not opt.is_visible():
                    continue
                text = (opt.inner_text() or "").strip()
                if text == sample_value and "is-disabled" not in (opt.get_attribute("class") or ""):
                    return opt
            except Exception:
                continue
        return None

    def _submit_query(self) -> None:
        ok = self.t.actions.click_button("查询")
        if not ok:
            btn = self.t._find_button(["查询"])
            if btn:
                btn.click()

    def _reset_after_field(self) -> None:
        ok = self.t.actions.click_button("重置")
        if not ok:
            btn = self.t._find_button(["重置"])
            if btn:
                btn.click()
        self._wait_for_table_refresh()

    def _wait_for_table_refresh(self, meta=None, field_name: Optional[str] = None) -> None:
        self.t.wait_for_loading(timeout=8000)
        try:
            self.t._table_utils().wait_for_table_load(timeout=12000)
        except Exception:
            pass
        self._wait_for_table_stable(meta, field_name)

    def _wait_for_table_stable(self, meta=None, field_name: Optional[str] = None) -> None:
        table = self.t._table_utils()._find_table()
        if table is None:
            return
        if meta is None:
            meta = self.t._table_utils().get_column_meta(table)

        start = time.time()
        last_value = None
        stable_hits = 0
        while time.time() - start < 2:
            rows = self.t._table_utils()._get_table_rows(table)
            if not rows:
                time.sleep(0.2)
                continue
            first_row = rows[0]
            if field_name:
                value = self.t._table_utils().get_cell_text_by_colname(first_row, meta, field_name)
            else:
                cells = self.t._table_utils()._get_row_cells_unified(first_row)
                value = (cells[0].inner_text() or "").strip() if cells else ""
            if value == last_value:
                stable_hits += 1
            else:
                stable_hits = 0
                last_value = value
            if stable_hits >= 1:
                return
            time.sleep(0.2)

    def _assert_rows(
        self,
        control_type: str,
        rows_after: List[Dict[str, str]],
        field_name: str,
        sample_value: str,
    ) -> Tuple[bool, str]:
        if control_type == "daterange":
            start_date = self._parse_date(sample_value)
            if start_date is None:
                reason = f"Query日期解析失败: field={field_name}, value={sample_value}"
                return False, reason
            end_date = start_date
            for idx, row in enumerate(rows_after):
                actual_value = (row.get(field_name) or "").strip()
                actual_date = self._parse_date(actual_value)
                if actual_date is None or not (start_date <= actual_date <= end_date):
                    reason = (
                        "Query校验失败：field={field}, match_type={match_type}, sample_value={sample_value}, "
                        "row_index={row_index}, actual_value={actual_value}"
                    ).format(
                        field=field_name,
                        match_type="in_range",
                        sample_value=sample_value,
                        row_index=idx + 1,
                        actual_value=actual_value,
                    )
                    return False, reason
            return True, ""

        if control_type == "select":
            for idx, row in enumerate(rows_after):
                actual_value = (row.get(field_name) or "").strip()
                if actual_value != sample_value:
                    reason = (
                        "Query校验失败：field={field}, match_type={match_type}, sample_value={sample_value}, "
                        "row_index={row_index}, actual_value={actual_value}"
                    ).format(
                        field=field_name,
                        match_type="eq",
                        sample_value=sample_value,
                        row_index=idx + 1,
                        actual_value=actual_value,
                    )
                    return False, reason
            return True, ""

        for idx, row in enumerate(rows_after):
            actual_value = (row.get(field_name) or "").strip()
            if sample_value not in actual_value:
                reason = (
                    "Query校验失败：field={field}, match_type={match_type}, sample_value={sample_value}, "
                    "row_index={row_index}, actual_value={actual_value}"
                ).format(
                    field=field_name,
                    match_type="contains",
                    sample_value=sample_value,
                    row_index=idx + 1,
                    actual_value=actual_value,
                )
                return False, reason
        return True, ""

    def _parse_date(self, raw: str) -> Optional[date]:
        if not raw:
            return None
        text = raw.strip()
        match = re.search(r"(\d{4}[/-]\d{1,2}[/-]\d{1,2})", text)
        if not match:
            return None
        date_text = match.group(1).replace("/", "-")
        try:
            return datetime.strptime(date_text, "%Y-%m-%d").date()
        except ValueError:
            return None
