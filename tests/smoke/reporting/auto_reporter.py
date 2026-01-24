from __future__ import annotations

from typing import Any, Dict, Iterable, Optional

from utils.logger import get_logger
from utils.reports.report_context import ReportContext

from tests.smoke.events.event_bus import EventBus
from tests.smoke.events.event_handlers import STATUS_FAIL, STATUS_PASS, STATUS_SOFT_FAIL
from tests.smoke.events.event_types import Event, EventType
from tests.smoke.stages.helpers import menu_path_str

logger = get_logger("AutoReporter")


class AutoReporter:
    """Listen to smoke events and persist data into ReportContext."""

    def __init__(self, report_ctx: ReportContext) -> None:
        self.report_ctx = report_ctx

    def connect(self, event_bus: EventBus) -> None:
        for event_type in (
            EventType.STAGE_STARTED,
            EventType.STAGE_ENDED,
            EventType.NAVIGATION_COMPLETED,
            EventType.CAPABILITIES_PROBED,
            EventType.FIELDS_EXTRACTED,
            EventType.DATA_GENERATED,
            EventType.ACTION_COMPLETED,
            EventType.ARTIFACT_CREATED,
            EventType.REPORT_READY,
        ):
            event_bus.subscribe(event_type, self._handle)

    # ------------------------------------------------------------------
    def _handle(self, event: Event) -> None:
        try:
            handler = {
                EventType.STAGE_STARTED: self._on_stage_started,
                EventType.STAGE_ENDED: self._on_stage_ended,
                EventType.NAVIGATION_COMPLETED: self._on_navigation_completed,
                EventType.CAPABILITIES_PROBED: self._on_capabilities_probed,
                EventType.FIELDS_EXTRACTED: self._on_fields_extracted,
                EventType.DATA_GENERATED: self._on_data_generated,
                EventType.ACTION_COMPLETED: self._on_action_completed,
                EventType.ARTIFACT_CREATED: self._on_artifact_created,
                EventType.REPORT_READY: self._on_report_ready,
            }.get(event.type)
            if handler:
                handler(event)
        except Exception:
            logger.exception("AutoReporter handler failed", extra={"event_type": event.type, "stage": event.stage})

    def _on_stage_started(self, event: Event) -> None:
        stage_name = event.data.get("stage_name") or event.stage or ""
        description = event.data.get("description", "")
        self.report_ctx.set_stage(stage_name, description=description)

    def _on_stage_ended(self, event: Event) -> None:
        duration_ms = self._duration(event.data)
        self.report_ctx.add_stage_record(
            stage_name=event.data.get("stage_name") or event.stage or "",
            status=event.data.get("status", STATUS_PASS),
            summary=event.data.get("summary", ""),
            error=event.data.get("error"),
            duration_ms=duration_ms,
        )

    def _on_navigation_completed(self, event: Event) -> None:
        menu_path = event.data.get("menu_path") or []
        menu_display = menu_path_str(menu_path) if isinstance(menu_path, Iterable) else str(menu_path)
        query_path = event.data.get("query_path", "")
        url = event.data.get("url", "")
        if menu_display or query_path:
            self.report_ctx.set_paths(menu_display, query_path)
        if url:
            self.report_ctx.set_page_url(url)

    def _on_capabilities_probed(self, event: Event) -> None:
        capabilities = event.data.get("capabilities") or {}
        self.report_ctx.set_capabilities(capabilities)
        visible_buttons = event.data.get("visible_buttons")
        if visible_buttons:
            self.report_ctx.add_step("capabilities.visible_buttons", {"buttons": visible_buttons})

    def _on_fields_extracted(self, event: Event) -> None:
        fields = event.data.get("fields") or {}
        category = fields.get("category", "unknown")
        items = fields.get("items") or []
        self.report_ctx.add_fields(category, items)

    def _on_data_generated(self, event: Event) -> None:
        data = event.data.get("data") or {}
        self.report_ctx.add_data(data)

    def _on_action_completed(self, event: Event) -> None:
        action = event.data.get("action", "")
        status = event.data.get("status", STATUS_PASS)
        result = event.data.get("result") or {}
        summary = event.data.get("summary") or result.get("summary") or ""
        if action:
            self.report_ctx.set_action(action, status=status)
        if summary:
            self.report_ctx.add_step("action.summary", {"action": action, "status": status, "summary": summary})
        if result:
            self.report_ctx.add_stage_data(event.stage or "", result)

    def _on_artifact_created(self, event: Event) -> None:
        artifacts = event.data.get("artifacts") or {}
        path = artifacts.get("path")
        if path:
            self.report_ctx.add_artifact_record(
                path=path,
                kind=artifacts.get("kind", "artifact"),
                label=artifacts.get("label"),
                meta=artifacts.get("meta"),
            )

    def _on_report_ready(self, event: Event) -> None:
        result = event.data.get("result") or {}
        final_status = result.get("final_status")
        if final_status:
            self.report_ctx.set_final_status(final_status)
        summary = result.get("message")
        if summary:
            self.report_ctx.add_step("pipeline.summary", {"final_status": final_status, "message": summary})

    @staticmethod
    def _duration(data: Dict[str, Any]) -> int:
        metrics = data.get("metrics") or {}
        duration_ms = metrics.get("duration_ms") if isinstance(metrics, dict) else None
        if duration_ms is None:
            duration_ms = data.get("duration_ms", 0)
        try:
            return int(duration_ms or 0)
        except Exception:
            return 0
