"""
模块职责:
    表格断言适配层（最终形态：以 TableUtils 为唯一入口）。

典型使用方式:
    TableAsserts(table_utils).assert_has_row({"名称": "示例"})

稳定性策略:
    - 断言前优先 waiter.table_ready（若可用）
    - 对比走 normalize_table_value，避免空白/日期格式差异造成误报
    - 失败时输出 diff + 首行快照（如可取）
"""

from __future__ import annotations

from typing import Any, Dict, Optional
import re

from utils.ui.table_utils import TableUtils


class TableAsserts:
    """表格断言适配层（只依赖 TableUtils）。"""

    def __init__(self, table_utils: TableUtils):
        self.table_utils = table_utils

    def _ensure_table_ready(self, timeout_ms: int = 15000) -> None:
        waiter = getattr(self.table_utils, "waiter", None)
        if waiter is not None:
            try:
                waiter.table_ready(timeout_ms=timeout_ms)
            except Exception:
                # 不强依赖：某些页面无明显 table_ready 信号，但 table_utils 仍可取值
                pass

    def assert_has_row(self, criteria: Dict[str, Any], *, timeout_ms: int = 15000) -> Dict[str, Any]:
        """
        断言表格存在满足 criteria 的行。

        Returns:
            命中的行 dict（便于后续继续断言/点击）。

        Raises:
            AssertionError: 未找到匹配行时抛出，包含 diff 与首行快照（若可取）。
        """
        if not isinstance(criteria, dict) or not criteria:
            raise ValueError("criteria 必须为非空 dict")

        self._ensure_table_ready(timeout_ms=timeout_ms)

        # 优先使用 TableUtils.find_row（如果存在）
        find_row = getattr(self.table_utils, "find_row", None)
        if callable(find_row):
            row_match = find_row(criteria, contains=True, timeout_ms=timeout_ms)
            if row_match:
                if isinstance(row_match, tuple):
                    return row_match[1]
                return row_match

        # fallback：扫描 rows
        rows = self.table_utils.get_rows()
        hit = self._scan_rows(rows, criteria)
        if hit is not None:
            return hit

        first = rows[0] if rows else {}
        diff = diff_normalized_rows(criteria, first) if first else {}
        raise AssertionError(
            f"未找到满足条件的行: criteria={self._normalize_map(criteria)}; "
            f"rows={len(rows)}; first_row={self._normalize_map(first)}; diff_to_first={diff}"
        )

    def assert_row_values(self, row: Dict[str, Any], expected: Dict[str, Any], *, strict: bool = True) -> None:
        """
        断言单行字段值。

        strict=True：标准化后完全相等
        strict=False：字符串允许 contains
        """
        if not isinstance(row, dict) or not isinstance(expected, dict):
            raise ValueError("row/expected 必须为 dict")

        diff = {}
        for k, v in expected.items():
            exp = normalize_table_value(v)
            act = normalize_table_value(row.get(k, ""))
            if strict:
                if exp != act:
                    diff[k] = {"expected": exp, "actual": act}
            else:
                if exp and exp not in act:
                    diff[k] = {"expected_contains": exp, "actual": act}

        if diff:
            raise AssertionError(f"行值断言失败: diff={diff}; row={self._normalize_map(row)}")

    def _scan_rows(self, rows: list[Dict[str, Any]], criteria: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        want = {k: normalize_table_value(v) for k, v in criteria.items()}
        for row in rows or []:
            ok = True
            for k, exp in want.items():
                act = normalize_table_value(row.get(k, ""))
                # 默认对 string 用 contains 更友好；非 string 用等价（已规范化为 str）
                if exp and exp not in act:
                    ok = False
                    break
            if ok:
                return row
        return None

    def _normalize_map(self, m: Dict[str, Any]) -> Dict[str, str]:
        return {k: normalize_table_value(v) for k, v in (m or {}).items()}


def normalize_table_value(value: Any) -> str:
    """
    规范化表格/查询值，便于断言对齐。

    - None -> ''
    - list/tuple/set -> 逗号拼接
    - 去多余空白/换行
    - 常见日期分隔符统一为 '-'
    """
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (list, tuple, set)):
        return ",".join([normalize_table_value(item) for item in value])

    text = str(value)
    text = " ".join(text.split())
    text = text.strip()

    # 日期/路径分隔符统一
    text = re.sub(r"[/.]", "-", text)
    text = text.replace("年", "-").replace("月", "-").replace("日", "")

    return text


def diff_normalized_rows(expected: Dict[str, Any], actual: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
    """
    对比表格行与期望值并返回标准化差异：
    - 仅对 expected 的 key 做比对
    """
    if not isinstance(expected, dict) or not isinstance(actual, dict):
        raise ValueError("expected/actual 必须为 dict")

    diff: Dict[str, Dict[str, str]] = {}
    for key, exp_value in expected.items():
        exp_norm = normalize_table_value(exp_value)
        act_norm = normalize_table_value(actual.get(key, ""))
        if exp_norm != act_norm:
            diff[key] = {"expected": exp_norm, "actual": act_norm}
    return diff
