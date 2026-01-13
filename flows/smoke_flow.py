from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from datetime import datetime

from playwright.sync_api import Locator

from utils.data.permission_loader import PageSpec
from utils.logger import get_logger
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.message_box import MessageBox
from utils.ui.query_check import QueryChecker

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
      - _dialog_utils / _form_handler / _table_utils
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
        dialog_utils = self.t._dialog_utils()
        d = dialog_utils.get_current_dialog()
        if d is None:
            dialog_utils.wait_for_dialog(timeout=15000)
            d = dialog_utils.get_current_dialog()
        if d is None:
            raise AssertionError("未找到弹窗容器")
        # 智能填充（用例内自造数据）
        filled = self.t._form_handler().fill_form_smart(container=d)
        if not filled:
            # 兜底：至少不要空表单提交
            raise AssertionError("智能填充结果为空（无法生成表单数据）")
        return filled

    def _ensure_edit_change(self, dialog: Locator, filled: Dict[str, Any]) -> Dict[str, Any]:
        if not filled:
            return filled
        for label, value in filled.items():
            if isinstance(value, str) and value:
                suffix = datetime.now().strftime("%H%M%S")
                new_value = f"{value}_{suffix}"
                updated = self.t._form_handler().fill_form({label: new_value}, container=dialog)
                if updated:
                    filled[label] = new_value
                break
        return filled

    def _assert_row_exists(self, criteria: Dict[str, str]) -> int:
        idx = self.t._table_utils().find_row_by_data(criteria)
        assert idx is not None, f"新增后未在表格找到行: {criteria}"
        return idx

    def _click_row_action(self, row_index: int, action: str) -> None:
        # 先尝试 data-test（行内）
        table = self.t.page.locator(".vxe-table, .el-table").first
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

        ok = self.t._table_utils().click_row_action(row_index, action_text=action)
        assert ok, f"点击行操作失败: row={row_index}, action={action}"

    def run_page(self, spec: PageSpec, soft_fail: bool = True) -> SmokePageResult:
        executed: List[str] = []
        soft_fails: List[str] = []
        errors: List[str] = []
        generated_data: Dict[str, Any] = {}
        fields: Dict[str, List[str]] = {"form": [], "table": [], "query": []}
        capabilities: Dict[str, bool] = {}
        query_check: Dict[str, Any] = {}

        page_name = " > ".join(spec.menu_path)
        probe = CapabilityProbe(self.t.page)
        mbox = MessageBox(self.t.page)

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
        caps = probe.probe()
        capabilities = {
            "query": bool(caps.query),
            "reset": bool(caps.reset),
            "create": bool(caps.create),
            "update": bool(caps.has_update),
            "delete_row": bool(caps.delete_row),
            "delete_batch": bool(caps.delete_batch),
            "delete": bool(caps.delete_batch),
        }

        # 3) 查询字段逐一验证（如果声明有“查询”动作）
        if spec.has_action("查询", "字典查询", "字典项查询"):
            if not caps.query:
                msg = "声明有查询权限，但UI未探测到查询按钮"
                (soft_fails if soft_fail else errors).append(msg)
            else:
                try:
                    checker = QueryChecker(self.t)
                    query_check = checker.run(page_name)
                    fields["query"].extend(query_check.get("query_fields", []))
                    soft_fails.extend(query_check.get("soft_fails", []))
                    errors.extend(query_check.get("errors", []))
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
                    self.t._table_utils().wait_for_table_load(timeout=12000)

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
                    dialog = self.t._dialog_utils().get_current_dialog()
                    if dialog:
                        filled2 = self._ensure_edit_change(dialog, filled2)
                    ok3, msg3 = self.t._submit_dialog()
                    assert ok3, msg3
                    self.t.wait_for_loading(timeout=12000)
                    self.t._table_utils().wait_for_table_load(timeout=12000)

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
                    row_index = self.t._table_utils().find_row_by_data(created_criteria)
                    assert row_index is not None, "删除前未找到行"
                    ok = self.t._table_utils().select_row(row_index)
                    assert ok, "勾选删除行失败"

                    delete_btn = self.t._find_button(["批量删除", "删除选中", "Delete Selected", "Batch Delete"])
                    assert delete_btn is not None, "未找到批量删除按钮"
                    delete_btn.click()

                    try:
                        mbox.wait_visible(timeout=8000)
                        mbox.click_confirm()
                    except Exception:
                        confirm = self.t.page.locator(
                            "xpath=//div[contains(@class,'el-message-box') and .//button]//button[.//span[normalize-space()='确定'] or normalize-space()='确定']"
                        ).first
                        if confirm.count() > 0 and confirm.is_visible():
                            confirm.click()

                    self.t.wait_for_loading(timeout=12000)
                    self.t._table_utils().wait_for_table_load(timeout=12000)

                    idx2 = self.t._table_utils().find_row_by_data(created_criteria)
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
