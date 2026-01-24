from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any, Dict, Optional

from tests.smoke.contexts.smoke_context import SmokeContext
from tests.smoke.events.event_bus import EventBus
from tests.smoke.events.event_handlers import STATUS_FAIL, STATUS_PASS, STATUS_SOFT_FAIL, build_error_payload
from tests.smoke.events.event_types import Event, EventType


@dataclass
class StageResult:
    status: str
    summary: str
    data: Dict[str, Any]


class BaseStage:
    name: str = "base"
    description: str = ""

    def __init__(self) -> None:
        self.event_bus: Optional[EventBus] = None
        self.context: Optional[SmokeContext] = None

    def setup(self, event_bus: EventBus, context: SmokeContext) -> None:
        self.event_bus = event_bus
        self.context = context

    def execute(self) -> Dict[str, Any]:
        if self.event_bus is None or self.context is None:
            raise RuntimeError(f"Stage '{self.name}' not setup")

        started = time.perf_counter()
        self.event_bus.emit(
            Event(
                type=EventType.STAGE_STARTED,
                stage=self.name,
                source=self.__class__.__name__,
                data={"stage_name": self.name, "description": self.description},
            )
        )

        try:
            result = self._execute_impl() or {}
            summary = result.get("summary") or f"{self.name} completed"
            duration_ms = int((time.perf_counter() - started) * 1000)
            stage_record = {
                "status": STATUS_PASS,
                "summary": summary,
                "duration_ms": duration_ms,
                **result,
            }
            self.context.record_stage_result(self.name, stage_record)
            self.event_bus.emit(
                Event(
                    type=EventType.STAGE_ENDED,
                    stage=self.name,
                    source=self.__class__.__name__,
                    data={
                        "stage_name": self.name,
                        "status": STATUS_PASS,
                        "summary": summary,
                        "metrics": {"duration_ms": duration_ms},
                    },
                )
            )
            return stage_record
        except Exception as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            error_payload = build_error_payload(exc)
            summary = error_payload.get("message") or f"{self.name} failed"
            stage_record = {
                "status": STATUS_FAIL,
                "summary": summary,
                "duration_ms": duration_ms,
                "error": error_payload,
            }
            self.context.record_stage_result(self.name, stage_record)
            self.event_bus.emit(
                Event(
                    type=EventType.STAGE_ENDED,
                    stage=self.name,
                    source=self.__class__.__name__,
                    data={
                        "stage_name": self.name,
                        "status": STATUS_FAIL,
                        "summary": summary,
                        "error": error_payload,
                        "metrics": {"duration_ms": duration_ms},
                    },
                )
            )
            raise

    # ---- helpers -------------------------------------------------
    def _emit(self, event_type: EventType, data: Dict[str, Any]) -> None:
        if self.event_bus is None:
            return
        payload = {"stage_name": self.name, **(data or {})}
        self.event_bus.emit(
            Event(type=event_type, stage=self.name, source=self.__class__.__name__, data=payload)
        )

    def _emit_action_executing(self, action: str, **data: Any) -> None:
        self._emit(EventType.ACTION_EXECUTING, {"action": action, **data})

    def _emit_action_completed(self, action: str, result: Dict[str, Any], status: str = STATUS_PASS, **data: Any) -> None:
        summary = result.get("summary") if isinstance(result, dict) else ""
        payload = {"action": action, "status": status, "result": result, "summary": summary, **data}
        self._emit(EventType.ACTION_COMPLETED, payload)

    def _emit_action_failed(self, action: str, error: Dict[str, Any], **data: Any) -> None:
        self._emit(EventType.ACTION_FAILED, {"action": action, "status": STATUS_FAIL, "error": error, **data})

    def _emit_fields_extracted(self, category: str, fields: Any) -> None:
        items = fields if isinstance(fields, list) else [fields]
        self._emit(EventType.FIELDS_EXTRACTED, {"fields": {"category": category, "items": items}})

    def _emit_data_generated(self, data: Dict[str, Any]) -> None:
        self._emit(EventType.DATA_GENERATED, {"data": data})

    def _emit_artifact_created(self, path: str, kind: str, label: Optional[str] = None, meta: Optional[Dict[str, Any]] = None) -> None:
        self._emit(
            EventType.ARTIFACT_CREATED,
            {"artifacts": {"path": str(path), "kind": kind, "label": label or kind, "meta": meta or {}}},
        )

    # ---- override ------------------------------------------------
    def _execute_impl(self) -> Dict[str, Any]:  # pragma: no cover - enforced via subclasses
        raise NotImplementedError


__all__ = ["BaseStage", "StageResult", "STATUS_PASS", "STATUS_FAIL", "STATUS_SOFT_FAIL"]
