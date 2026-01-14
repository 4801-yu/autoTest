"""
模块职责:
    表格断言适配层。

典型使用方式:
    TableAsserts(table_utils).assert_has_row({"名称": "示例"})

常见失败原因与排查:
    - 表头与数据未对齐或表格尚未渲染完成
"""

from __future__ import annotations

from typing import Any, Dict
import re

from utils.ui.table_utils import TableUtils


class TableAsserts:
    """表格断言适配层。"""

    def __init__(self, table_utils: TableUtils):
        self.table_utils = table_utils

    def assert_has_row(self, criteria: dict) -> None:
        """断言表格存在行。"""
        # TODO: 等待 DOM 接入
        pass

    def assert_row_values(self, row, expected: dict) -> None:
        """断言行值。"""
        # TODO: 等待 DOM 接入
        pass


def normalize_table_value(value: Any) -> str:
    """
    规范化表格/查询值，便于断言对齐。

    Args:
        value: 原始值（表格或表单取值）。

    Returns:
        规范化后的字符串。

    Raises:
        ValueError: 当传入为无法序列化的复杂对象时。

    示例:
        normalize_table_value(" 2024/01/02 ") -> "2024-01-02"

    排查点:
        - 表格输出包含隐藏字符或换行
        - 日期/数值格式不一致导致断言失败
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
    text = re.sub(r"[/.]", "-", text)
    text = text.replace("年", "-").replace("月", "-").replace("日", "")
    return text


def diff_normalized_rows(expected: Dict[str, Any], actual: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
    """
    对比表格行与期望值并返回标准化差异。

    Args:
        expected: 期望值字典。
        actual: 实际值字典。

    Returns:
        差异字典，包含 expected/actual。

    Raises:
        ValueError: 当 expected/actual 非字典时。

    示例:
        diff = diff_normalized_rows({"名称": "A"}, {"名称": "A "})
        diff == {}  # True

    排查点:
        - 字段名未对齐导致找不到列
        - 单元格文本包含额外空白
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
