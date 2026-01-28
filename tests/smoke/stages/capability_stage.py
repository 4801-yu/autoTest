from __future__ import annotations

from typing import Any, Dict, Iterable, List

from config.test_config import test_config

from ..events.event_types import EventType
from .base_stage import BaseStage


class CapabilityStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(name="capability", description="Probe page capabilities")

    def _execute_impl(self) -> Dict[str, Any]:
        base_test = self.context.base_test

        # 短预算等待表格就绪，降低“按钮尚未渲染/行内操作列未出现”的误判概率
        wait_cfg = test_config.WAIT
        ok = base_test.waiter.wait_with_budget(
            wait_cfg.get("capability_budget_ms", 5000),
            checks=[("table_ready", base_test.waiter.try_table_ready, {"selector": "table_root"})],
            poll_ms=200,
            fast_ms=wait_cfg.get("fast_timeout_ms", 1500),
            reason="能力探测前等待表格渲染",
            name="wait.capability.table_ready",
        )
        if not ok:
            self.context.add_warning("能力探测前表格未在预算内就绪", {"budget_ms": wait_cfg.get("capability_budget_ms", 5000)})

        visible_buttons = self._collect_visible_buttons()
        button_details = self._collect_button_details()

        capabilities = {
            "query": self._has_any(visible_buttons, ["查询", "搜索", "检索"]),
            "reset": self._has_any(visible_buttons, ["重置", "清空"]),
            "create": self._has_any(visible_buttons, ["新增", "新建", "添加", "创建"]),
            "update": self._has_any(visible_buttons, ["编辑", "修改", "更新"]),
            "edit": self._has_any(visible_buttons, ["编辑"]),
            "delete": self._has_any(visible_buttons, ["删除", "移除"]),
            "batch_delete": self._has_any(visible_buttons, ["批量删除", "批量移除"]),
            "import": self._has_any(visible_buttons, ["导入"]),
            "export": self._has_any(visible_buttons, ["导出"]),
        }
        permission_status = {
            "query": self._permission_state(button_details, base_test, ["查询", "搜索", "检索"]),
            "reset": self._permission_state(button_details, base_test, ["重置", "清空"]),
            "create": self._permission_state(button_details, base_test, ["新增", "新建", "添加", "创建"]),
            "update": self._permission_state(button_details, base_test, ["编辑", "修改", "更新"]),
            "delete": self._permission_state(button_details, base_test, ["删除", "移除"]),
            "batch_delete": self._permission_state(button_details, base_test, ["批量删除", "批量移除"]),
            "import": self._permission_state(button_details, base_test, ["导入"]),
            "export": self._permission_state(button_details, base_test, ["导出"]),
        }

        self.context.set_capabilities(capabilities)

        payload = {
            "summary": "Capabilities probed",
            "capabilities": capabilities,
            "permission_status": permission_status,
            "visible_buttons": visible_buttons,
            "button_details": button_details[:20],
        }
        self._emit(EventType.CAPABILITIES_PROBED, payload)
        return payload

    def _collect_visible_buttons(self) -> List[str]:
        page = self.context.base_test.page
        locator = page.locator("button:visible, .el-button:visible, .ant-btn:visible")
        texts = locator.all_text_contents() if locator.count() > 0 else []
        normalized: List[str] = []
        seen = set()
        for text in texts:
            value = " ".join((text or "").split()).strip()
            if not value or value in seen:
                continue
            seen.add(value)
            normalized.append(value)
        return normalized

    def _collect_button_details(self) -> List[Dict[str, Any]]:
        page = self.context.base_test.page
        locator = page.locator("button:visible, .el-button:visible, .ant-btn:visible")
        details: List[Dict[str, Any]] = []
        for idx in range(locator.count()):
            item = locator.nth(idx)
            text = " ".join((item.text_content() or "").split()).strip()
            if not text:
                continue
            disabled = item.is_disabled() if hasattr(item, "is_disabled") else False
            class_name = (item.get_attribute("class") or "").lower()
            disabled = disabled or "disabled" in class_name
            details.append({"text": text, "disabled": disabled})
        return details

    def _permission_state(self, buttons: List[Dict[str, Any]], base_test, aliases: List[str]) -> str:
        normalized_aliases = [alias.replace(" ", "") for alias in aliases]
        for btn in buttons:
            text = (btn.get("text") or "").replace(" ", "")
            if any(alias in text for alias in normalized_aliases):
                return "visible-but-disabled" if btn.get("disabled") else "visible"
        if base_test.has_forbidden(normalized_aliases):
            return "backend-forbidden"
        return "hidden"

    @staticmethod
    def _has_any(buttons: Iterable[str], aliases: List[str]) -> bool:
        normalized_buttons = [b.replace(" ", "") for b in buttons]
        for alias in aliases:
            target = alias.replace(" ", "")
            if any(target in btn for btn in normalized_buttons):
                return True
        return False


__all__ = ["CapabilityStage"]
