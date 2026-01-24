from __future__ import annotations

from typing import Any, Dict, Iterable, List

from tests.smoke.events.event_types import EventType

from .base_stage import BaseStage


CAPABILITY_KEYWORDS: Dict[str, Iterable[str]] = {
    "query": ("查询", "搜索", "query", "search"),
    "reset": ("重置", "清空", "reset", "clear"),
    "create": ("新增", "创建", "新建", "添加", "create", "add"),
    "update": ("编辑", "修改", "更新", "edit", "update"),
    "edit": ("编辑", "修改", "更新", "edit", "update"),
    "delete": ("删除", "移除", "delete", "remove"),
    "batch_delete": ("批量删除", "批删", "batch delete"),
    "import": ("导入", "import"),
    "export": ("导出", "export"),
}


class CapabilityStage(BaseStage):
    name = "capability"
    description = "Probe page capabilities"

    def _execute_impl(self) -> Dict[str, Any]:
        assert self.context is not None
        base_test = self.context.base_test

        root = base_test.page.locator("body").first
        visible_buttons = self._visible_buttons(root)

        capabilities: Dict[str, bool] = {}
        lowered = [text.lower() for text in visible_buttons]
        for key, keywords in CAPABILITY_KEYWORDS.items():
            capabilities[key] = any(keyword.lower() in text for keyword in keywords for text in lowered)

        # derive action hints
        capabilities["has_actions"] = bool(visible_buttons)

        self.context.set_capabilities(capabilities, visible_buttons=visible_buttons)
        self._emit(
            EventType.CAPABILITIES_PROBED,
            {
                "capabilities": capabilities,
                "visible_buttons": visible_buttons,
                "summary": f"Detected {len(visible_buttons)} visible buttons",
            },
        )
        return {"capabilities": capabilities, "visible_buttons": visible_buttons, "summary": "Capabilities probed"}

    def _visible_buttons(self, root) -> List[str]:
        buttons = root.locator("button, .el-button, .ant-btn")
        texts: List[str] = []
        seen: set[str] = set()
        for idx in range(buttons.count()):
            btn = buttons.nth(idx)
            try:
                if not btn.is_visible():
                    continue
                text = (btn.inner_text() or "").strip()
                if not text or text in seen:
                    continue
                seen.add(text)
                texts.append(text)
            except Exception:
                continue
        return texts
