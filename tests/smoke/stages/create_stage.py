from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from config.test_config import test_config
from utils.helpers import ActionFailedError, AssertionFailedError
from utils.ui.form_utils import ControlType, FieldMeta

from .base_stage import BaseStage


class CreateStage(BaseStage):
    """
    Create 闭环（对齐旧 SmokeFlow 行为）：
    - 数据生成：auto_{label}_{HHMMSS}（避免重复，便于定位）
    - 控件探测/填充：完全沿用旧逻辑的 ControlType 分支 + strict=False
    - item_index：优先按 form-item 索引定位 content 并调用 fill_content
    - UPLOAD：记录并跳过
    - 单字段失败：允许跳过（不强制中断），只要最终 filled 非空即可
    - criteria：优先 编码/名称/单号/编号，取 1~2 个；否则取第一个字段
    """

    def __init__(self) -> None:
        super().__init__("create", "执行新增动作闭环（与旧逻辑一致）")

    def _execute_impl(self) -> Dict[str, Any]:
        base_test = self.context.base_test

        # 1) 能力检查（与旧逻辑一致：create capability 缺失直接 fail/skip 由上层决定）
        if not self.context.capabilities.get("create", False):
            raise ActionFailedError(
                "新增按钮不存在",
                code="CAPABILITY_MISSING",
                context={"action": "CREATE"},
                url=base_test.page.url,
            )

        # 2) 点击新增
        base_test.finder.button("新增").click()

        # 3) 打开弹窗并填充（旧逻辑）
        dialog_root = base_test.dialog_utils.current_root()
        if dialog_root is None:
            raise AssertionError("未找到弹窗容器（Dialog root）")

        filled = self._open_dialog_and_fill(dialog_root)

        # 事件：表单字段（旧版 fields["form"] 的精神）
        self._emit_fields_extracted("form", list(filled.keys()))
        self._emit_data_generated(filled)

        # 4) 提交
        ok, msg = base_test.submit_dialog(title="新增", wait_refresh=True)
        if not ok:
            raise AssertionError(f"提交失败: {msg}")

        # 5) 预算式等待（短路 + 任一满足）
        wait_cfg = test_config.WAIT
        ok = base_test.waiter.wait_with_budget(
            wait_cfg.get("submit_budget_ms", 10000),
            checks=[
                ("dialog_gone", base_test.waiter.try_dialog_gone, {"selector": "dialog"}),
                ("table_ready", base_test.waiter.try_table_ready, {"selector": "table_root"}),
                ("loading_gone", base_test.waiter.try_loading_gone, {"selector": "loading"}),
            ],
            fallback_checks=[
                ("network_idle", lambda: base_test.waiter.try_network_idle(300), {"state": "networkidle"}),
            ],
            poll_ms=200,
            fast_ms=wait_cfg.get("fast_timeout_ms", 1500),
            reason="提交后等待页面就绪",
            name="wait.create.after_submit",
        )
        if not ok:
            raise ActionFailedError(
                "提交后页面未在预算内就绪",
                code="CREATE_WAIT_TIMEOUT",
                context={"budget_ms": wait_cfg.get("submit_budget_ms", 10000)},
                url=base_test.page.url,
            )

        # 6) criteria 与表格定位（旧逻辑）
        criteria = self._pick_row_criteria(filled)
        row_index = self._assert_row_exists(criteria)

        result = {
            "filled_data": filled,
            "criteria": criteria,
            "row_index": row_index,
            "primary_keys": [{"key": k, "value": str(v)} for k, v in criteria.items()][:3],
        }

        # 事件：动作完成
        self._emit_action_completed("CREATE", result, status="PASSED")
        return result

    # ----------------------------
    # 旧版对齐：value 生成
    # ----------------------------
    def _gen_value(self, label: str) -> str:
        # 完全对齐旧 SmokeFlow：auto_{label}_{HHMMSS}
        suffix = datetime.now().strftime("%H%M%S")
        safe_label = (label or "").strip()
        return f"auto_{safe_label}_{suffix}"

    # ----------------------------
    # 旧版对齐：criteria 选择
    # ----------------------------
    def _pick_row_criteria(self, filled: Dict[str, Any]) -> Dict[str, str]:
        keys = list(filled.keys())
        pri = [k for k in keys if any(x in k for x in ["编码", "名称", "单号", "编号"])]
        use = pri[:2] if pri else keys[:1]
        crit: Dict[str, str] = {}
        for k in use:
            v = filled.get(k)
            if v is None or v == "":
                continue
            crit[k] = str(v)
        return crit

    def _assert_row_exists(self, criteria: Dict[str, str]) -> int:
        idx = self.context.base_test.table_utils.find_row(
            criteria,
            contains=True,
            timeout_ms=test_config.WAIT.get("find_row_timeout_ms", 8000),
            limit=test_config.WAIT.get("find_row_limit", 20),
        )
        if idx is None:
            raise AssertionFailedError(
                f"新增后未在表格找到行: {criteria}",
                code="CREATE_ASSERT_FAILED",
                context={"criteria": criteria},
                url=self.context.base_test.page.url,
            )
        return idx

    # ----------------------------
    # 旧版对齐：填充逻辑（ControlType + strict=False + item_index）
    # ----------------------------
    def _open_dialog_and_fill(self, dialog_root) -> Dict[str, Any]:
        t = self.context.base_test
        report_ctx = getattr(t, "report_ctx", None)

        filled: Dict[str, Any] = {}
        fields = t.form_utils.extract_fields(dialog_root)

        for field in fields:
            if field.disabled:
                continue

            try:
                control_type = field.control_type
                value: Any

                if control_type in (ControlType.INPUT, ControlType.JSON_INPUT):
                    value = self._gen_value(field.label)
                elif control_type == ControlType.NUMBER_INPUT:
                    value = 1
                elif control_type == ControlType.DATE_PICKER:
                    value = datetime.now().strftime("%Y-%m-%d")
                elif control_type == ControlType.SWITCH:
                    value = True
                elif control_type in (ControlType.RADIO, ControlType.CHECKBOX):
                    value = "__AUTO_FIRST__"
                elif control_type in (
                    ControlType.SELECT,
                    ControlType.DICT_SELECT,
                    ControlType.TREE_SELECT,
                    ControlType.REMOTE_SELECT,
                ):
                    value = "__AUTO_FIRST__"
                elif control_type == ControlType.UPLOAD:
                    # 旧逻辑：记录并跳过
                    if report_ctx:
                        report_ctx.add_step(
                            "form.fill.skip",
                            {
                                "label": field.label,
                                "control_type": control_type.value,
                                "reason": "upload_skip",
                            },
                        )
                    continue
                else:
                    value = self._gen_value(field.label)

                # item_index 分支：完全对齐旧逻辑
                actual: Any
                item_index: Optional[int] = None
                if getattr(field, "raw_selectors", None) and field.raw_selectors.get("item_index") is not None:
                    try:
                        item_index = int(field.raw_selectors["item_index"])
                    except (TypeError, ValueError):
                        item_index = None

                if item_index is not None:
                    items = dialog_root.locator(".el-form-item:visible, .ant-form-item:visible, .form-item:visible")
                    if items.count() > item_index:
                        item = items.nth(item_index)
                        content = item.locator(".el-form-item__content, .ant-form-item-control, .form-item__content")
                        if content.count() > 0:
                            actual = t.form_utils.fill_content(
                                content.first,
                                value,
                                control_type=control_type,
                            )
                        else:
                            actual = t.form_utils.fill(dialog_root, field.label, value, strict=False)
                    else:
                        actual = t.form_utils.fill(dialog_root, field.label, value, strict=False)
                else:
                    actual = t.form_utils.fill(dialog_root, field.label, value, strict=False)

                filled[field.label] = actual

                if report_ctx:
                    report_ctx.add_step(
                        "form.fill.result",
                        {
                            "label": field.label,
                            "control_type": control_type.value,
                            "value": actual,
                        },
                    )

            except Exception as exc:
                # 旧逻辑：不强行中断，允许跳过复杂控件/展示字段
                if report_ctx:
                    report_ctx.add_step(
                        "form.fill.result",
                        {
                            "label": field.label,
                            "control_type": field.control_type.value,
                            "value": "",
                            "error": str(exc),
                        },
                    )
                continue

        if not filled:
            raise AssertionError("无法生成表单数据（可填字段为空或全部填充失败）")

        return filled


__all__ = ["CreateStage"]
