from __future__ import annotations

from typing import Any, Dict

from ..events.event_types import Event, EventType
from .report_builder import ReportBuilder


class AutoReporter:
    def __init__(self, report_ctx) -> None:
        self.report_ctx = report_ctx
        self._builder = ReportBuilder()
        # 注册自定义详情渲染器
        if hasattr(self.report_ctx, "set_html_builder"):
            self.report_ctx.set_html_builder(self._builder.render)

    def connect(self, event_bus) -> None:
        event_bus.subscribe(EventType.STAGE_STARTED, self._on_stage_started)
        event_bus.subscribe(EventType.STAGE_ENDED, self._on_stage_ended)
        event_bus.subscribe(EventType.NAVIGATION_COMPLETED, self._on_navigation_completed)
        event_bus.subscribe(EventType.CAPABILITIES_PROBED, self._on_capabilities_probed)
        event_bus.subscribe(EventType.FIELDS_EXTRACTED, self._on_fields_extracted)
        event_bus.subscribe(EventType.DATA_GENERATED, self._on_data_generated)
        event_bus.subscribe(EventType.ACTION_COMPLETED, self._on_action_completed)
        event_bus.subscribe(EventType.ARTIFACT_CREATED, self._on_artifact_created)
        event_bus.subscribe(EventType.REPORT_READY, self._on_report_ready)

    # ---------------- listeners ----------------
    def _on_stage_started(self, event: Event) -> None:
        stage_name = event.data.get("stage_name") or event.stage or ""
        self.report_ctx.set_stage(stage_name)

    def _on_stage_ended(self, event: Event) -> None:
        stage_name = event.data.get("stage_name") or event.stage or ""
        status = event.data.get("status", "")
        summary = event.data.get("summary", "")
        error = event.data.get("error")
        duration_ms = (event.data.get("metrics") or {}).get("duration_ms", 0)
        result = event.data.get("result") or {}
        self.report_ctx.add_stage_record(stage_name, status, summary, error=error, duration_ms=duration_ms, result=result)
        if error:
            self.report_ctx.add_error(error)

    def _on_navigation_completed(self, event: Event) -> None:
        url = event.data.get("url", "")
        menu_path = event.data.get("menu_path") or []
        query_path = event.data.get("query_path", "")
        self.report_ctx.set_page_url(url)
        if menu_path or query_path:
            self.report_ctx.set_paths(menu_path, query_path)

    def _on_capabilities_probed(self, event: Event) -> None:
        capabilities = event.data.get("capabilities") or {}
        visible_buttons = event.data.get("visible_buttons") or []
        self.report_ctx.set_capabilities(capabilities)
        if visible_buttons:
            self.report_ctx.add_step("capabilities.visible_buttons", {"buttons": visible_buttons})

    def _on_fields_extracted(self, event: Event) -> None:
        fields = event.data.get("fields") or {}
        category = fields.get("category", "")
        items = fields.get("items") or []
        self.report_ctx.add_fields(category, items)

    def _on_data_generated(self, event: Event) -> None:
        data = event.data.get("data") or {}
        self.report_ctx.add_data(data)

    def _on_action_completed(self, event: Event) -> None:
        action = event.data.get("action") or ""
        status = event.data.get("status") or ""
        summary = event.data.get("summary") or ""
        result = event.data.get("result") or {}
        self.report_ctx.set_action(action)
        if status:
            self.report_ctx.set_final_status(status)
        if summary:
            self.report_ctx.add_step(f"action.{action.lower()}.summary", {"status": status, "summary": summary})
        if result:
            self.report_ctx.add_step(f"action.{action.lower()}.result", {"result": result})

    def _on_artifact_created(self, event: Event) -> None:
        artifact = event.data.get("artifacts") or {}
        path = artifact.get("path")
        kind = artifact.get("kind", "artifact")
        label = artifact.get("label")
        meta = artifact.get("meta")
        if path:
            self.report_ctx.add_artifact(path, kind=kind, label=label, meta=meta)

    def _on_report_ready(self, event: Event) -> None:
        result = event.data.get("result") or {}
        final_status = result.get("final_status")
        if final_status:
            self.report_ctx.set_final_status(final_status)
        for warning in result.get("warnings") or []:
            self.report_ctx.add_warning(warning)
        for error in result.get("errors") or []:
            self.report_ctx.add_error(error)
        self.report_ctx.set_result(result)


__all__ = ["AutoReporter"]
