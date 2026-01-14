"""
模块职责:
    表单断言适配层（最终形态：以 FormUtils 为唯一入口）。

典型使用方式:
    FormAsserts(form_utils).assert_field_value("名称", "示例")

稳定性策略:
    - 表单根优先判定：QueryPanel root -> Dialog root（若 probe 提供）-> 页面表单兜底
    - label 不存在时，输出可见字段列表，便于诊断
"""

from __future__ import annotations

from typing import Any, Optional, List

from utils.ui.form_utils import FormUtils
from utils.ui.asserts.table_asserts import normalize_table_value


class FormAsserts:
    """表单断言适配层（只依赖 FormUtils）。"""

    def __init__(self, form_utils: FormUtils):
        self.form_utils = form_utils

    def _locate_form_root(self):
        """
        表单根定位优先级：
        1) QueryPanel root（查询区）
        2) Dialog root（若 CapabilityProbe 提供）
        3) 页面内 form（兜底）
        """
        probe = self.form_utils.probe
        page = self.form_utils.page

        # 1) QueryPanel
        try:
            root = probe.locate_query_panel_root()
            if root and root.is_visible():
                return root
        except Exception:
            pass

        # 2) Dialog（可选能力）
        for name in ("locate_dialog_root", "locate_visible_dialog_root", "dialog_root"):
            fn = getattr(probe, name, None)
            if callable(fn):
                try:
                    root = fn()
                    if root and root.is_visible():
                        return root
                except Exception:
                    pass

        # 3) fallback：页面表单
        cand = page.locator("form:visible, .el-form:visible, .ant-form:visible").first
        return cand

    def _visible_labels(self, root) -> List[str]:
        """
        尽可能列出 root 下可见字段 label（用于错误诊断）。
        """
        try:
            fields = self.form_utils.extract_fields(root)
            labels = [f.label for f in fields if getattr(f, "label", None)]
            # 去重保持顺序
            seen = set()
            uniq = []
            for x in labels:
                if x not in seen:
                    seen.add(x)
                    uniq.append(x)
            return uniq
        except Exception:
            return []

    def assert_field_visible(self, label: str) -> None:
        root = self._locate_form_root()
        if root is None:
            raise AssertionError("未找到表单根节点")

        # 优先用 extract_fields 判断是否存在（更可诊断）
        labels = self._visible_labels(root)
        if labels and label not in labels:
            raise AssertionError(f"字段不可见或不存在: {label}. 可见字段: {labels}")

        # 再用 get 做一次“可取值”的确认（strict=False 允许部分控件取不到值但能定位）
        _ = self.form_utils.get(root, label, strict=False)

    def assert_field_value(self, label: str, expected: Any, *, strict: bool = True) -> None:
        root = self._locate_form_root()
        if root is None:
            raise AssertionError("未找到表单根节点")

        actual = self.form_utils.get(root, label, strict=False)
        exp_norm = normalize_table_value(expected)
        act_norm = normalize_table_value(actual)

        if strict:
            if exp_norm != act_norm:
                labels = self._visible_labels(root)
                raise AssertionError(
                    f"字段值不一致: {label}, expected={exp_norm}, actual={act_norm}. 可见字段: {labels}"
                )
        else:
            # 非严格：允许包含（常见于多选/拼接）
            if exp_norm and exp_norm not in act_norm:
                labels = self._visible_labels(root)
                raise AssertionError(
                    f"字段值不匹配(contains): {label}, expected_contains={exp_norm}, actual={act_norm}. 可见字段: {labels}"
                )
