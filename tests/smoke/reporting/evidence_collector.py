from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict

from utils.logger import get_logger
from utils.reports.report_context import ReportContext

from tests.smoke.events.event_bus import EventBus
from tests.smoke.events.event_types import Event, EventType
from tests.smoke.stages.helpers import now_token, safe_slug

logger = get_logger("EvidenceCollector")


class EvidenceCollector:
    """Capture lightweight evidence screenshots on key smoke events."""

    def __init__(self, base_test, report_ctx: ReportContext, event_bus: EventBus, *, full_page: bool = False) -> None:
        self.base_test = base_test
        self.report_ctx = report_ctx
        self.event_bus = event_bus
        self.full_page = full_page

    def connect(self) -> None:
        self.event_bus.subscribe(EventType.NAVIGATION_COMPLETED, self._on_navigation_completed)
        self.event_bus.subscribe(EventType.ACTION_COMPLETED, self._on_action_completed)
        self.event_bus.subscribe(EventType.VERIFICATION_COMPLETED, self._on_verification_completed)

    # ------------------------------------------------------------------
    def _on_navigation_completed(self, event: Event) -> None:
        self._capture("navigation_arrived", stage=event.stage or "navigation")

    def _on_action_completed(self, event: Event) -> None:
        action = (event.data.get("action") or "action").lower()
        labels: Dict[str, str] = {
            "query": "query_completed",
            "create": "create_submitted",
            "update": "update_submitted",
            "delete": "delete_submitted",
        }
        label = labels.get(action, f"{action}_completed")
        self._capture(label, stage=event.stage or action)

    def _on_verification_completed(self, event: Event) -> None:
        action = event.data.get("action") or "verification"
        self._capture(f"verification_{action}", stage=event.stage or "verification")

    def _capture(self, label: str, *, stage: str) -> None:
        try:
            path = self._artifact_path(label)
            self.base_test.page.screenshot(path=str(path), full_page=self.full_page)
            self.event_bus.emit(
                Event(
                    type=EventType.ARTIFACT_CREATED,
                    stage=stage,
                    source=self.__class__.__name__,
                    data={
                        "stage_name": stage,
                        "artifacts": {
                            "path": str(path),
                            "kind": "screenshot",
                            "label": label,
                            "meta": {"full_page": self.full_page},
                        },
                    },
                )
            )
        except Exception:
            logger.exception("Evidence capture failed", extra={"label": label, "stage": stage})

    def _artifact_path(self, label: str) -> Path:
        self.report_ctx.ensure_artifacts_dir()
        slug = safe_slug(label)
        filename = f"{slug}_{now_token()}.png"
        return self.report_ctx.artifacts_dir / filename
