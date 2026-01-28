"""
模块职责:
    TableUtils 是表格语义中心，统一 vxe/非vxe 表格列解析、按列名取值与行操作。

关键设计点（基于 element.txt）:
    - vxe：rowid 标识行；colid(如 col_22) 标识列；
      表头 th[colid] 与行 td[colid] 一一对应，取值必须优先走 colid 绑定。
    - vxe 固定列会渲染 fixed-left/right 的重复 header/body：
      必须限定在 .vxe-table--main-wrapper 的 body--wrapper/header body--wrapper 读取，避免重复。

典型使用方式:
    table = TableUtils(page, finder, waiter, probe, report)

    # 1) 默认：按行返回
    rows = table.get_rows(limit=20)

    # 2) rich：单元格带 name/index/key/value
    rows_rich = table.get_rows(limit=20, rich=True)

    # 3) 指定列：按行返回（仅这些列）
    rows = table.get_rows(columns=["客户编码", "客户名称"])

    # 4) 按列返回：输入列名获取该列所有行的值
    codes = table.get_rows(columns=["客户编码"], as_columns=True)

常见失败原因与排查:
    - 表头与数据列错位：优先检查 colid/key 是否正确提取与绑定
    - 读取到重复表头/行：检查是否误读 fixed-left/right wrapper
    - 表格未渲染：使用 Waiter.table_ready / refresh_complete
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Union

from playwright.sync_api import Locator, Page

from config.test_config import test_config
from utils.helpers import ActionFailedError, AssertionFailedError, ElementNotFoundError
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
    key: Optional[str] = None  # vxe: colid (col_22), ant/element: data-field 等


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
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.probe = probe
        self.report = report
        self.last_source: str = "dom"
        self._last_api_rows: List[Dict[str, Any]] = []
        self._last_api_response: Dict[str, Any] = {}
        self._bind_response_listener()

    def _bind_response_listener(self) -> None:
        if getattr(self.page, "_table_utils_listener_bound", False):
            return

        def _handle_response(response) -> None:
            try:
                if response.request.method != "GET":
                    return
                content_type = response.headers.get("content-type", "")
                if "application/json" not in content_type:
                    return
                data = response.json()
            except Exception:
                return
            rows = self._extract_list_rows(data)
            if rows:
                self._last_api_rows = rows
                self._last_api_response = {
                    "url": response.url,
                    "status": response.status,
                    "method": response.request.method,
                    "count": len(rows),
                }

        self.page.on("response", _handle_response)
        setattr(self.page, "_table_utils_listener_bound", True)

    # ---------------------------
    # Public API
    # ---------------------------

    def get_headers(self) -> List[ColumnMeta]:
        """
        获取表头列信息。

        Returns:
            ColumnMeta 列表。
        """
        self.waiter.table_ready()
        columns = self._collect_columns()

        # 报告里只展示列名即可
        if self.report:
            self.report.add_table_snapshot([c.name for c in columns], [])
        return columns

    def get_rows(
        self,
        limit: Optional[int] = 20,
        *,
        prefer: str = "api",
        columns: Optional[List[str]] = None,
        rich: bool = False,
        as_columns: bool = False,
    ) -> Union[
        List[Dict[str, Any]],
        List[Dict[str, Dict[str, Any]]],
        List[Any],
        Dict[str, List[Any]],
    ]:
        """
        获取表格数据（支持指定列、rich 输出、按列返回）。

        Args:
            limit: 限制行数（None 表示不限制）。
            columns: 指定列名列表，仅返回这些列（按“列名语义”匹配）。
            rich: True 时，单元格返回 {name,index,key,value} 结构。
            as_columns: True 时按列返回（列向量）。

        Returns:
            - as_columns=False（默认）:
                - rich=False: List[Dict[str, Any]]
                - rich=True : List[Dict[str, Dict[str, Any]]]
            - as_columns=True:
                - columns 单列: List[Any]
                - columns 多列: Dict[str, List[Any]]
        """
        prefer = (prefer or "api").lower()
        data_sources = self._resolve_sources(prefer)

        for source in data_sources:
            if source == "api":
                rows = self._rows_from_api()
            elif source == "store":
                rows = self._rows_from_store()
            else:
                rows = None

            if rows:
                self.last_source = source
                return self._rows_from_records(
                    rows,
                    limit=limit,
                    columns=columns,
                    rich=rich,
                    as_columns=as_columns,
                    source=source,
                )

        self.last_source = "dom"
        metas = self.get_headers()
        selected_names = self._resolve_column_names(metas, columns)
        meta_by_name = {m.name: m for m in metas}

        rows = self._body_rows()
        total = rows.count()
        if limit is not None:
            total = min(total, limit)

        data_values: List[Dict[str, Any]] = []
        data_rich: List[Dict[str, Dict[str, Any]]] = []

        for row_idx in range(total):
            row = rows.nth(row_idx)
            cells = self._data_cells(row)

            # 只有当列没有稳定 key 时，才做数量一致性强校验（避免误判）
            if any(col.key is None for col in metas):
                self._ensure_cell_alignment(metas, cells, row_idx)

            if rich:
                row_r: Dict[str, Dict[str, Any]] = {}
                for name in selected_names:
                    col = meta_by_name[name]
                    cell = self._cell_by_column(row, cells, col)
                    value = (cell.text_content() or "").strip()
                    row_r[name] = {"name": col.name, "index": col.index, "key": col.key, "value": value}
                data_rich.append(row_r)
            else:
                row_d: Dict[str, Any] = {}
                for name in selected_names:
                    col = meta_by_name[name]
                    cell = self._cell_by_column(row, cells, col)
                    value = (cell.text_content() or "").strip()
                    row_d[name] = value
                data_values.append(row_d)

        # 报告快照：仍以列名展示（rich 时展示结构也可直接落地到 pytest-html）
        if self.report:
            preview = (data_rich if rich else data_values)[:3]
            self.report.add_table_snapshot(selected_names, preview)
            self.report.add_step(
                "table.rows.source",
                {"source": self.last_source, "count": len(data_values if not rich else data_rich)},
            )

        # 按列返回（输入列名获取列数据）
        if as_columns:
            if not selected_names:
                return {}

            if rich:
                if len(selected_names) == 1:
                    k = selected_names[0]
                    return [r[k]["value"] for r in data_rich]
                return {k: [r[k]["value"] for r in data_rich] for k in selected_names}

            if len(selected_names) == 1:
                k = selected_names[0]
                return [r.get(k, "") for r in data_values]
            return {k: [r.get(k, "") for r in data_values] for k in selected_names}

        return data_rich if rich else data_values

    def _resolve_sources(self, prefer: str) -> List[str]:
        if prefer == "store":
            return ["store", "api", "dom"]
        if prefer == "dom":
            return ["dom"]
        return ["api", "store", "dom"]

    def _rows_from_api(self) -> Optional[List[Dict[str, Any]]]:
        if self._last_api_rows:
            return list(self._last_api_rows)
        return None

    def _rows_from_store(self) -> Optional[List[Dict[str, Any]]]:
        try:
            rows = self.page.evaluate(
                """() => {
                    const roots = [
                        window.__PINIA__ || null,
                        window.__store || null,
                        window.store || null,
                        window.__STORE__ || null,
                        window.__INITIAL_STATE__ || null,
                        window.__APP_STORE__ || null,
                        window.__VUEX__ || null,
                    ].filter(Boolean);
                    const seen = new Set();
                    const isPlain = (obj) => obj && typeof obj === "object" && !Array.isArray(obj);
                    const pickRows = (arr) => {
                        if (!Array.isArray(arr) || !arr.length) return null;
                        if (arr.length > 0 && isPlain(arr[0])) return arr.slice(0, 200);
                        return null;
                    };
                    const walk = (obj, depth=0) => {
                        if (!obj || depth > 4) return null;
                        if (seen.has(obj)) return null;
                        seen.add(obj);
                        if (Array.isArray(obj)) {
                            const rows = pickRows(obj);
                            if (rows) return rows;
                        }
                        if (!isPlain(obj)) return null;
                        for (const key of Object.keys(obj)) {
                            const val = obj[key];
                            const rows = pickRows(val);
                            if (rows) return rows;
                            const nested = walk(val, depth + 1);
                            if (nested) return nested;
                        }
                        return null;
                    };
                    for (const root of roots) {
                        const rows = walk(root, 0);
                        if (rows) return rows;
                    }
                    return null;
                }"""
            )
            if isinstance(rows, list) and rows:
                return rows
        except Exception:
            return None
        return None

    def _rows_from_records(
        self,
        rows: List[Dict[str, Any]],
        *,
        limit: Optional[int],
        columns: Optional[List[str]],
        rich: bool,
        as_columns: bool,
        source: str,
    ):
        trimmed = rows[:limit] if limit is not None else list(rows)
        if not trimmed:
            return []
        headers = list(trimmed[0].keys())
        selected_names = self._resolve_column_names(
            [ColumnMeta(name=h, index=i) for i, h in enumerate(headers)],
            columns,
        )
        data_values: List[Dict[str, Any]] = []
        data_rich: List[Dict[str, Dict[str, Any]]] = []
        for row in trimmed:
            if rich:
                row_r: Dict[str, Dict[str, Any]] = {}
                for name in selected_names:
                    value = row.get(name, "")
                    row_r[name] = {"name": name, "index": headers.index(name), "key": None, "value": value}
                data_rich.append(row_r)
            else:
                row_d = {name: row.get(name, "") for name in selected_names}
                data_values.append(row_d)

        if self.report:
            preview = (data_rich if rich else data_values)[:3]
            self.report.add_table_snapshot(selected_names, preview)
            self.report.add_step(
                "table.rows.source",
                {"source": source, "count": len(data_values if not rich else data_rich)},
            )

        if as_columns:
            if not selected_names:
                return {}
            if rich:
                if len(selected_names) == 1:
                    k = selected_names[0]
                    return [r[k]["value"] for r in data_rich]
                return {k: [r[k]["value"] for r in data_rich] for k in selected_names}
            if len(selected_names) == 1:
                k = selected_names[0]
                return [r.get(k, "") for r in data_values]
            return {k: [r.get(k, "") for r in data_values] for k in selected_names}

        return data_rich if rich else data_values

    def _extract_list_rows(self, payload: Any) -> List[Dict[str, Any]]:
        if isinstance(payload, list) and payload and isinstance(payload[0], dict):
            return payload
        if not isinstance(payload, dict):
            return []
        for key in ("data", "result", "rows", "list", "records", "items"):
            value = payload.get(key)
            if isinstance(value, list) and value and isinstance(value[0], dict):
                return value
            if isinstance(value, dict):
                for subkey in ("list", "rows", "records", "items"):
                    subval = value.get(subkey)
                    if isinstance(subval, list) and subval and isinstance(subval[0], dict):
                        return subval
        return []

    def first_row(self) -> Dict[str, Any]:
        """返回首行数据（兼容旧用法）。"""
        rows = self.get_rows(limit=1)
        return rows[0] if rows else {}

    def find_row(
        self,
        criteria: Dict[str, Any],
        *,
        contains: bool = False,
        limit: Optional[int] = None,
        timeout_ms: Optional[int] = None,
        poll_interval_ms: Optional[int] = None,
    ) -> Optional[tuple[int, Dict[str, Any]]]:
        """
        根据列名匹配行并返回 (row_index, row_dict)。

        兼容旧调用方式：
            - 仍支持 contains/limit 参数
            - 未命中时返回 None
        """
        if not isinstance(criteria, dict) or not criteria:
            return None

        if limit is None:
            limit = test_config.WAIT.get("find_row_limit", 20)
        if timeout_ms is None:
            timeout_ms = test_config.WAIT.get("find_row_timeout_ms", 8000)
        if poll_interval_ms is None:
            poll_interval_ms = test_config.WAIT.get("find_row_poll_interval_ms", 250)

        timeout_ms = max(int(timeout_ms), 0)
        deadline = time.time() + (timeout_ms / 1000 if timeout_ms else 0)
        last_rows: List[Dict[str, Any]] = []

        while True:
            if timeout_ms > 0:
                try:
                    self.waiter.table_ready(timeout_ms=min(1500, max(timeout_ms, 0) or 1500))
                except Exception:
                    # 某些页面没有明显 table_ready 信号，继续尝试读取
                    pass

            last_rows = self.get_rows(limit=limit)
            for idx, row in enumerate(last_rows):
                if self._row_matches(row, criteria, contains=contains):
                    if self.report:
                        self.report.add_step(
                            "table.find_row",
                            {"criteria": criteria, "index": idx, "contains": contains, "hit": row},
                        )
                    return idx, row

            if timeout_ms == 0 or time.time() >= deadline:
                break

            remaining_ms = max(int((deadline - time.time()) * 1000), 0)
            sleep_ms = min(max(poll_interval_ms, 50), remaining_ms) if remaining_ms else poll_interval_ms
            time.sleep(max(sleep_ms, 0) / 1000)

        if self.report:
            self.report.add_step(
                "table.find_row",
                {"criteria": criteria, "index": None, "contains": contains, "rows_scanned": len(last_rows)},
            )
            try:
                preview_rows = self.get_rows(limit=5)
                if preview_rows:
                    self.report.add_table_snapshot(list(preview_rows[0].keys()), preview_rows[:5])
            except Exception:
                pass
        return None

    def row_count(self) -> int:
        """快速获取表格行数（当前页）。"""
        try:
            return self._body_rows().count()
        except Exception:
            return 0

    def click_row(self, index: int) -> None:
        """点击行。"""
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
        点击行内按钮（支持 vxe fixed-right 操作列）。
        """
        if self.probe.is_vxe_table():
            main_row = self._body_rows().nth(index)
            if main_row.count() == 0:
                raise ElementNotFoundError(
                    f"未找到表格行: {index}",
                    code="TABLE_ROW_NOT_FOUND",
                    context={"index": index},
                    url=self.page.url,
                )

            # vxe 主表行具备 rowid，用于定位 fixed-right 对应行
            rowid = main_row.get_attribute("rowid") or ""
            # fixed-right 操作列区域
            fixed_wrapper = self.page.locator(
                ".vxe-table--main-wrapper .vxe-table--body-wrapper.fixed-right--wrapper tbody"
            )
            if fixed_wrapper.count() > 0 and rowid:
                fixed_row = fixed_wrapper.locator(f"tr[rowid='{rowid}']")
                # 先按文本“编辑”找按钮
                btn = fixed_row.locator(
                    f"xpath=.//button[.//span[normalize-space()='{action_text}'] or normalize-space()='{action_text}']"
                )
                if btn.count() > 0:
                    btn.first.click()
                    return

                # 再按 data-test（许多页面会给 /xxx/edit）
                btn2 = fixed_row.locator(
                    "css=button[data-test*='/edit'], button[data-test*='edit']"
                ).filter(has_text=action_text)
                if btn2.count() > 0:
                    btn2.first.click()
                    return

            # fallback：如果页面没有 fixed-right（或 rowid 不可用），仍尝试在当前行内找
            btn_fallback = main_row.locator(
                f"xpath=.//button[.//span[normalize-space()='{action_text}'] or normalize-space()='{action_text}']"
            )
            if btn_fallback.count() == 0:
                raise ElementNotFoundError(
                    f"未找到行内按钮: {action_text}",
                    code="ROW_ACTION_NOT_FOUND",
                    context={"index": index, "action_text": action_text, "rowid": rowid},
                    url=self.page.url,
                )
            btn_fallback.first.click()
            return

        # 非 vxe：保持原逻辑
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

    def click_row_action(self, index: int, action_text: str) -> None:
        """点击行内按钮（仅做定位与点击）。"""
        row = self._body_rows().nth(index)
        if row.count() == 0:
            raise ActionFailedError(
                f"未找到表格行: {index}",
                code="TABLE_ROW_NOT_FOUND",
                context={"index": index, "action_text": action_text},
                url=self.page.url,
            )

        action_text = (action_text or "").strip()
        selectors = [
            (
                "xpath=.//*[self::button or self::a or self::span]"
                f"[normalize-space()='{action_text}' or .//span[normalize-space()='{action_text}']]"
            ),
            (
                "xpath=.//*[self::button or self::a or self::span]"
                f"[contains(normalize-space(),'{action_text}') "
                f"or .//span[contains(normalize-space(),'{action_text}')]]"
            ),
            f"[aria-label*='{action_text}'], [title*='{action_text}']",
        ]

        last_error: Exception | None = None
        for selector in selectors:
            candidates = row.locator(selector)
            if candidates.count() == 0:
                continue
            try:
                candidates.first.click(timeout=3000)
                return
            except Exception as exc:  # noqa: BLE001 - 保留最后错误用于诊断
                last_error = exc
                continue

        raise ActionFailedError(
            f"未找到行内按钮: {action_text}",
            code="ROW_ACTION_NOT_FOUND",
            context={"index": index, "action_text": action_text, "error": str(last_error) if last_error else ""},
            url=self.page.url,
        )

    def toggle_row_checkbox(self, index: int, checked: bool = True) -> None:
        """切换行复选框到目标状态（用于批量删除等）。"""
        row = self._body_rows().nth(index)
        if row.count() == 0:
            raise ActionFailedError(
                f"未找到表格行: {index}",
                code="TABLE_ROW_NOT_FOUND",
                context={"index": index, "checked": checked},
                url=self.page.url,
            )

        candidates = row.locator(
            "input[type='checkbox'], .el-checkbox__original, .ant-checkbox-input, [role='checkbox']"
        )
        if candidates.count() == 0:
            raise ActionFailedError(
                "未找到行复选框",
                code="ROW_CHECKBOX_NOT_FOUND",
                context={"index": index, "checked": checked},
                url=self.page.url,
            )

        target = candidates.first
        current: bool | None = None
        try:
            current = target.is_checked()
        except Exception:
            aria_checked = (target.get_attribute("aria-checked") or "").lower()
            if aria_checked in {"true", "false"}:
                current = aria_checked == "true"

        if current is None or current != checked:
            try:
                target.click(timeout=3000)
            except Exception as exc:  # noqa: BLE001
                raise ActionFailedError(
                    "切换行复选框失败",
                    code="ROW_CHECKBOX_TOGGLE_FAILED",
                    context={"index": index, "checked": checked, "error": str(exc)},
                    url=self.page.url,
                ) from exc

    def select_row_checkbox(self, index: int) -> None:
        """勾选行复选框（兼容旧接口）。"""
        self.toggle_row_checkbox(index, checked=True)

    def assert_row_equals(self, index: int, expected: Dict[str, Any]) -> None:
        """断言行数据与期望一致。"""
        rows = self.get_rows(limit=index + 1)
        if index >= len(rows):
            raise AssertionFailedError(
                f"表格行索引越界: {index}",
                code="TABLE_ROW_OUT_OF_RANGE",
                context={"index": index},
                url=self.page.url,
            )
        actual = rows[index]
        for key, value in expected.items():
            if actual.get(key) != value:
                raise AssertionFailedError(
                    f"表格行断言失败: {key}",
                    code="TABLE_ASSERT_FAILED",
                    context={"expected": expected, "actual": actual},
                    url=self.page.url,
                )

    # ---------------------------
    # Locators (critical: avoid fixed duplicates)
    # ---------------------------

    def _header_cells(self) -> Locator:
        """定位表头单元格（避免 fixed 重复）。"""
        if self.probe.is_vxe_table():
            # 只取主表头（main-wrapper 下 body--wrapper），避免 fixed-left/right 的重复 header
            return self.page.locator(
                ".vxe-table--main-wrapper "
                ".vxe-table--header-wrapper.body--wrapper "
                "th[colid]"
            )

        # Element UI：主表头（fixed header wrapper 不在 .el-table__header-wrapper 内）
        # Ant：优先取主滚动表头（固定列会有副表），native table 兜底
        return self.page.locator(
            ".el-table__header-wrapper th, "
            ".ant-table-container .ant-table-header thead th, "
            ".ant-table-thead th, "
            "table thead th"
        )

    def _body_rows(self) -> Locator:
        """定位表格行。"""
        if self.probe.is_vxe_table():
            # 仅取主表 body（body--wrapper），排除 fixed-right/fixed-left 的 wrapper
            return self.page.locator(
                ".vxe-table--main-wrapper .vxe-table--body-wrapper.body--wrapper tbody tr"
            )
        return self.page.locator(
            ".el-table__body-wrapper tbody tr, .ant-table-tbody tr, table tbody tr"
        )

    # ---------------------------
    # Column parsing
    # ---------------------------

    def _collect_columns(self) -> List[ColumnMeta]:
        """
        解析表头列并输出稳定的列元信息。

        vxe：优先使用 th[colid] 作为 key（col_22），并以此实现“表头-数据”严格绑定。
        """
        headers = self._header_cells()
        columns: List[ColumnMeta] = []

        for idx in range(headers.count()):
            cell = headers.nth(idx)
            raw_text = (cell.text_content() or "").strip()
            label = self._normalize_header(raw_text)
            key = self._extract_column_key(cell)

            # vxe：没有 colid 的 header 通常是分组/空白，不作为叶子列
            if self.probe.is_vxe_table() and not key:
                continue

            if self._is_utility_column(cell, label):
                continue

            if not label:
                label = f"COL_{len(columns)}"

            columns.append(ColumnMeta(name=label, index=len(columns), key=key))

        # 防御性去重：按 key 优先，否则按 name
        dedup: List[ColumnMeta] = []
        seen_key: set[str] = set()
        seen_name: set[str] = set()
        for col in columns:
            if col.key:
                if col.key in seen_key:
                    continue
                seen_key.add(col.key)
            else:
                if col.name in seen_name:
                    continue
                seen_name.add(col.name)
            dedup.append(col)

        return dedup

    def _normalize_header(self, text: str) -> str:
        """规范化表头文本，压缩空白。"""
        return " ".join(text.split()).strip()

    def _extract_column_key(self, cell: Locator) -> Optional[str]:
        """
        提取表头与数据列可共享的 key，用于稳定绑定。

        vxe：th[colid='col_22']
        其他：data-field/field/data-column-id 等
        """
        candidates = ["data-colid", "colid", "data-field", "field", "data-column-id"]
        for attr in candidates:
            value = cell.get_attribute(attr)
            if value:
                return value.strip()
        return None

    def _is_utility_column(self, cell: Locator, label: str) -> bool:
        """判断是否为选择/序号等辅助列。"""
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

    # ---------------------------
    # Cell extraction & binding
    # ---------------------------

    def _data_cells(self, row: Locator) -> List[Locator]:
        """
        获取行内可用的数据单元格列表（已剔除选择/序号列）。
        注意：vxe 的 td 就是 .vxe-body--column，避免用 "td, .vxe-body--column" 造成重复。
        """
        if self.probe.is_vxe_table():
            cells = row.locator("td.vxe-body--column")
        else:
            cells = row.locator("td")

        data_cells: List[Locator] = []
        for idx in range(cells.count()):
            cell = cells.nth(idx)
            class_name = (cell.get_attribute("class") or "").lower()
            if any(token in class_name for token in ["col--checkbox", "col--seq", "col--radio", "selection", "checkbox", "index"]):
                continue
            data_cells.append(cell)
        return data_cells

    def _cell_by_column(self, row: Locator, cells: List[Locator], column: ColumnMeta) -> Locator:
        """
        根据 ColumnMeta 获取对应单元格。

        - 有 key：强制按 key(colid/field) 定位
        - 无 key：退化为 index（并依赖 _ensure_cell_alignment 强校验）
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

        # 无 key：按 index 取（强校验保证不越界且不错位）
        if column.index >= len(cells):
            raise AssertionFailedError(
                "表格列索引越界，可能存在错位/隐藏列导致的列解析问题",
                code="TABLE_COLUMN_INDEX_OUT_OF_RANGE",
                context={"column": column.name, "index": column.index, "cell_count": len(cells)},
                url=self.page.url,
            )
        return cells[column.index]

    def _cell_by_key(self, row: Locator, key: str) -> Optional[Locator]:
        """
        在行内使用 key 定位单元格。

        vxe：优先 td[colid='{key}']（严格一一对应）
        其他：data-colid / data-field / field / data-column-id
        """
        if self.probe.is_vxe_table():
            cell = row.locator(f"td[colid='{key}'], .vxe-body--column[colid='{key}']")
            if cell.count() > 0:
                return cell.first

            row_id = row.get_attribute("rowid")
            if row_id:
                fallback_row = self.page.locator(
                    ".vxe-table--main-wrapper "
                    ".vxe-table--body-wrapper.body--wrapper "
                    f"tbody tr[rowid='{row_id}']"
                )
                fallback_cell = fallback_row.locator(f"td[colid='{key}']")
                if fallback_cell.count() > 0:
                    return fallback_cell.first

            header = self.page.locator(
                ".vxe-table--main-wrapper "
                ".vxe-table--header-wrapper.body--wrapper "
                f"th[colid='{key}']"
            )
            if header.count() > 0:
                try:
                    header.first.scroll_into_view_if_needed(timeout=2000)
                except Exception:
                    pass
                retry_cell = row.locator(f"td[colid='{key}']")
                if retry_cell.count() > 0:
                    return retry_cell.first

            return None

        selector = (
            f"[data-colid='{key}'], [colid='{key}'], [data-field='{key}'], "
            f"[field='{key}'], [data-column-id='{key}']"
        )
        cell = row.locator(selector)
        if cell.count() > 0:
            return cell.first
        return None

    def _ensure_cell_alignment(self, columns: List[ColumnMeta], cells: List[Locator], row_idx: int) -> None:
        """校验表头与数据单元格数量一致，避免错位。"""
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

    # ---------------------------
    # Helpers
    # ---------------------------

    def _resolve_column_names(self, metas: List[ColumnMeta], wanted: Optional[List[str]]) -> List[str]:
        """
        将输入列名解析为实际列名（去空白、大小写不敏感），并做存在性校验。
        """
        available = [m.name for m in metas]
        if not wanted:
            return available

        norm = lambda s: " ".join(str(s).split()).strip().lower()
        mapping = {norm(name): name for name in available}

        resolved: List[str] = []
        missing: List[str] = []
        for w in wanted:
            real = mapping.get(norm(w))
            if real:
                resolved.append(real)
            else:
                missing.append(w)

        if missing:
            raise AssertionFailedError(
                "指定列名在表头中不存在",
                code="TABLE_COLUMN_NOT_FOUND",
                context={"wanted": wanted, "missing": missing, "available": available},
                url=self.page.url,
            )
        return resolved

    def _row_matches(self, row: Dict[str, Any], match: Dict[str, Any], *, contains: bool) -> bool:
        if not match:
            return False
        for key, expected in match.items():
            exp = self._normalize_value(expected)
            act = self._normalize_value(row.get(key, ""))
            if contains:
                if exp and exp not in act:
                    return False
            else:
                if exp != act:
                    return False
        return True

    @staticmethod
    def _normalize_value(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, (list, tuple, set)):
            return ",".join([TableUtils._normalize_value(item) for item in value])
        text = " ".join(str(value).split()).strip()
        return text
