from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from datetime import datetime

from playwright.sync_api import Locator

from utils.data.permission_loader import PageSpec
from utils.logger import get_logger

logger = get_logger("SmokeFlow")


@dataclass
class SmokePageResult:
    page: str
    menu_path: List[str]
    query_path: Optional[str]
    declared_actions: List[str]
    display_name: str
    capabilities: Dict[str, bool]       # UI 探测到的能力开关。
    generated_data: Dict[str, Any]
    fields: Dict[str, List[str]]
    executed: List[str]
    soft_fails: List[str]
    errors: List[str]
    query_check: Dict[str, Any]


class SmokeFlow:
    """
    依赖 BaseTest 提供：
      - navigate_to(menu_path, query_path)
      - wait_for_ready_anchor / wait_for_loading
      - dialog_utils / form_utils / table_utils / query_panel
      - _submit_dialog / check_error_notification
    """

    def __init__(self, base_test):
        self.t = base_test

    def _pick_row_criteria(self, filled: Dict[str, Any]) -> Dict[str, str]:
        # 优先编码/名称/单号，否则取第一个字段
        keys = list(filled.keys())
        pri = [k for k in keys if any(x in k for x in ["编码", "名称", "单号"])]
        use = pri[:2] if pri else keys[:1]
        crit = {}
        for k in use:
            v = filled.get(k)
            if v is None:
                continue
            crit[k] = str(v)
        return crit

    def _open_dialog_and_fill(self) -> Dict[str, Any]:
        dialog_utils = self.t.dialog_utils
        d = dialog_utils.current_root()
        if d is None:
            raise AssertionError("未找到弹窗容器")
        # 简单填充：根据字段元信息尝试填入默认值
        filled: Dict[str, Any] = {}
        for field in self.t.form_utils.extract_fields(d):
            if field.disabled:
                continue
            value = f"auto_{field.label}"
            self.t.form_utils.fill(d, field.label, value, strict=False)
            filled[field.label] = value
        if not filled:
            raise AssertionError("无法生成表单数据")
        return filled

    def _ensure_edit_change(self, dialog: Locator, filled: Dict[str, Any]) -> Dict[str, Any]:
        if not filled:
            return filled
        for label, value in filled.items():
            if isinstance(value, str) and value:
                suffix = datetime.now().strftime("%H%M%S")
                new_value = f"{value}_{suffix}"
                self.t.form_utils.fill(dialog, label, new_value, strict=False)
                filled[label] = new_value
                break
        return filled

    def _assert_row_exists(self, criteria: Dict[str, str]) -> int:
        idx = self.t.table_utils.find_row(criteria)
        assert idx is not None, f"新增后未在表格找到行: {criteria}"
        return idx

    def _click_row_action(self, row_index: int, action: str) -> None:
        # 先尝试 data-test（行内）
        try:
            rows = self.t.page.locator(
                "xpath=//tr[contains(@class,'vxe-body--row') or contains(@class,'el-table__row') or ./td]"
            ).all()
            if 0 <= row_index < len(rows):
                row = rows[row_index]
                dt = "edit" if action == "编辑" else "delete"
                btn = row.locator(f"[data-test='{dt}']").first
                if btn.count() > 0 and btn.is_visible():
                    btn.click()
                    return
        except Exception:
            pass

        self.t.table_utils.click_action_in_row(row_index, action_text=action)

    def run_page(self, spec: PageSpec, soft_fail: bool = True) -> SmokePageResult:
        executed: List[str] = []
        soft_fails: List[str] = []
        errors: List[str] = []
        generated_data: Dict[str, Any] = {}
        fields: Dict[str, List[str]] = {"form": [], "table": [], "query": []}
        capabilities: Dict[str, bool] = {}
        query_check: Dict[str, Any] = {}

        page_name = " > ".join(spec.menu_path)
        mbox = self.t.dialog_utils

        # 1) 导航
        ok = self.t.navigate_to(spec.menu_path, query_path=spec.query_path)
        error_msg = self.t.check_error_notification()
        if not ok:
            errors.append("导航失败")
        if error_msg:
            errors.append(f"页面查询报错: {error_msg}")
        if not ok or error_msg:
            return SmokePageResult(
                page=page_name,
                menu_path=list(spec.menu_path),
                query_path=spec.query_path,
                declared_actions=spec.actions,
                display_name=page_name,
                capabilities=capabilities,
                generated_data=generated_data,
                fields=fields,
                executed=executed,
                soft_fails=soft_fails,
                errors=errors,
                query_check=query_check,
            )

        self.t.wait_for_ready_anchor(timeout_ms=12000)

        # 2) 探测
        capabilities = {
            "query": self.t.finder.exists("查询", by="text"),
            "reset": self.t.finder.exists("重置", by="text"),
            "create": self.t.finder.exists("新增", by="text"),
            "update": True,
            "delete_row": True,
            "delete_batch": self.t.finder.exists("批量删除", by="text"),
            "delete": self.t.finder.exists("删除", by="text"),
        }

        # 3) 查询字段逐一验证（如果声明有“查询”动作）
        if spec.has_action("查询", "字典查询", "字典项查询"):
            if not caps.query:
                msg = "声明有查询权限，但UI未探测到查询按钮"
                (soft_fails if soft_fail else errors).append(msg)
            else:
                try:
                    titles = self.t.query_panel.get_query_titles()
                    query_check = {"query_fields": titles, "soft_fails": [], "errors": []}
                    fields["query"].extend(titles)
                    executed.append("query_check")
                except Exception as e:
                    errors.append(f"查询执行失败: {e}")

        # 4) 新增（如果声明有新增）
        created_criteria: Optional[Dict[str, str]] = None
        created_row_index: Optional[int] = None

        if spec.has_action("新增"):
            if not caps.create:
                msg = "声明有新增权限，但UI未探测到新增按钮"
                (soft_fails if soft_fail else errors).append(msg)
            else:
                try:
                    caps.create.click()
                    filled = self._open_dialog_and_fill()
                    generated_data.update(filled)
                    fields["form"].extend([k for k in filled.keys() if k])
                    ok2, msg2 = self.t._submit_dialog()
                    assert ok2, msg2

                    # 等待刷新
                    self.t.wait_for_loading(timeout=12000)
                    self.t.table_utils.waiter.table_ready(timeout_ms=12000)

                    criteria = self._pick_row_criteria(filled)
                    created_row_index = self._assert_row_exists(criteria)
                    created_criteria = criteria

                    executed.append("create")
                except Exception as e:
                    errors.append(f"新增失败: {e}")

        # 5) 编辑（如果声明有编辑）
        if spec.has_action("编辑") and created_row_index is not None:
            if not caps.has_update:
                msg = "声明有编辑权限，但UI未探测到行内编辑入口"
                (soft_fails if soft_fail else errors).append(msg)
            else:
                try:
                    self._click_row_action(created_row_index, "编辑")
                    filled2 = self._open_dialog_and_fill()
                    generated_data.update(filled2)
                    fields["form"].extend([k for k in filled2.keys() if k])
                    dialog = self.t.dialog_utils.current_root()
                    if dialog:
                        filled2 = self._ensure_edit_change(dialog, filled2)
                    ok3, msg3 = self.t._submit_dialog()
                    assert ok3, msg3
                    self.t.wait_for_loading(timeout=12000)
                    self.t.table_utils.waiter.table_ready(timeout_ms=12000)

                    # 强断言：仍能定位到该行（至少不丢失）
                    assert created_criteria is not None
                    self._assert_row_exists(created_criteria)

                    executed.append("update")
                except Exception as e:
                    errors.append(f"编辑失败: {e}")

        # 6) 删除（如果声明有删除/批量删除）
        if (spec.has_action("删除", "批量删除") and created_row_index is not None):
            if not caps.delete_batch:
                msg = "声明有删除权限，但UI未探测到批量删除入口"
                (soft_fails if soft_fail else errors).append(msg)
            else:
                try:
                    assert created_criteria is not None
                    row_index = self.t.table_utils.find_row(created_criteria)
                    assert row_index is not None, "删除前未找到行"
                    self.t.table_utils.click_row(row_index)

                    delete_btn = self.t._find_button(["批量删除", "删除选中", "Delete Selected", "Batch Delete"])
                    assert delete_btn is not None, "未找到批量删除按钮"
                    delete_btn.click()

                    try:
                        mbox.confirm()
                    except Exception:
                        pass

                    self.t.wait_for_loading(timeout=12000)
                    self.t.table_utils.waiter.table_ready(timeout_ms=12000)

                    idx2 = self.t.table_utils.find_row(created_criteria)
                    assert idx2 is None, f"删除后仍能找到行: {created_criteria}"

                    executed.append("delete")
                except Exception as e:
                    errors.append(f"删除失败: {e}")

        return SmokePageResult(
            page=page_name,
            menu_path=list(spec.menu_path),
            query_path=spec.query_path,
            declared_actions=spec.actions,
            display_name=page_name,
            capabilities=capabilities,
            generated_data=generated_data,
            fields=fields,
            executed=executed,
            soft_fails=soft_fails,
            errors=errors,
            query_check=query_check,
        )
