from __future__ import annotations

from typing import Any, Dict
import time

from utils.logger import get_logger

from ..events.event_types import Event, EventType

logger = get_logger("EvidenceCollector")


class EvidenceCollector:
    def __init__(self, base_test, report_ctx, event_bus, *, enabled: bool = True) -> None:
        self.base_test = base_test
        self.report_ctx = report_ctx
        self.event_bus = event_bus
        self.enabled = enabled

    def connect(self) -> None:
        if not self.enabled:
            return
        self.event_bus.subscribe(EventType.NAVIGATION_COMPLETED, self._on_navigation_completed)
        self.event_bus.subscribe(EventType.ACTION_COMPLETED, self._on_action_completed)
        self.event_bus.subscribe(EventType.VERIFICATION_COMPLETED, self._on_verification_completed)

    def _on_navigation_completed(self, event: Event) -> None:
        self._capture("页面到达", meta={"event": event.type.value, "url": event.data.get("url", "")})

    def _on_action_completed(self, event: Event) -> None:
        action = event.data.get("action", "ACTION")
        self._capture(f"{action}_完成", meta={"event": event.type.value, "action": action})

    def _on_verification_completed(self, event: Event) -> None:
        action = event.data.get("action", "VERIFY")
        self._capture(f"{action}_验证完成", meta={"event": event.type.value, "action": action})

    def _capture(self, label: str, *, kind: str = "screenshot", meta: Dict[str, Any] | None = None) -> None:
        if not self.enabled:
            return
        try:
            ts = time.strftime("%Y%m%d_%H%M%S")
            path = self.report_ctx.artifact_filename(label=label, ext="png", timestamp=ts)
            self.report_ctx.ensure_artifacts_dir()
            self.base_test.page.screenshot(path=str(path), full_page=True)
            artifact = {"path": str(path), "kind": kind, "label": label, "meta": meta or {}}
            self.event_bus.emit(Event(type=EventType.ARTIFACT_CREATED, data={"artifacts": artifact}, stage="evidence", source=self.__class__.__name__))
        except Exception as exc:
            # 证据收集失败不影响主流程
            try:
                self.report_ctx.add_warning({"message": "evidence capture failed", "context": {"label": label, "error": str(exc)}})
            except Exception:
                logger.warning("evidence capture failed: %s", exc)
            return


__all__ = ["EvidenceCollector"]
