from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional
import time

from ..events.event_handlers import build_error_payload
from ..events.event_types import Event, EventType


@dataclass
class BaseStage:
    name: str
    description: str = ""

    def setup(self, event_bus, context) -> None:
        self.event_bus = event_bus
        self.context = context

    def execute(self) -> Dict[str, Any]:
        if not getattr(self, "event_bus", None) or not getattr(self, "context", None):
            raise RuntimeError(f"Stage not setup: {self.name}")

        start = time.time()
        self._emit(EventType.STAGE_STARTED, {"stage_name": self.name, "summary": self.description})

        try:
            result = self._execute_impl() or {}
            duration_ms = int((time.time() - start) * 1000)
            summary = result.get("summary") or self.description or f"{self.name} completed"
            record = {
                "status": "PASS",
                "summary": summary,
                "duration_ms": duration_ms,
                "result": result,
            }
            self.context.stage_results[self.name] = record
            self._emit(
                EventType.STAGE_ENDED,
                {
                    "stage_name": self.name,
                    "status": "PASS",
                    "summary": summary,
                    "metrics": {"duration_ms": duration_ms},
                    "result": result,
                },
            )
            return result
        except Exception as exc:  # noqa: BLE001 - 需要统一异常收敛
            duration_ms = int((time.time() - start) * 1000)
            error_payload = build_error_payload(exc)
            summary = error_payload.get("message") or f"{self.name} failed"
            record = {
                "status": "FAIL",
                "summary": summary,
                "duration_ms": duration_ms,
                "error": error_payload,
            }
            self.context.stage_results[self.name] = record
            self._emit(
                EventType.STAGE_ENDED,
                {
                    "stage_name": self.name,
                    "status": "FAIL",
                    "summary": summary,
                    "error": error_payload,
                    "metrics": {"duration_ms": duration_ms},
                },
            )
            raise

    # ---------------- emit helpers ----------------
    def _emit(self, event_type: EventType, data: Optional[Dict[str, Any]] = None) -> None:
        payload = {**(data or {}), "stage_name": self.name}
        self.event_bus.emit(Event(type=event_type, data=payload, stage=self.name, source=self.__class__.__name__))

    def _emit_action_executing(self, action: str, summary: str = "", **data: Any) -> None:
        self._emit(EventType.ACTION_EXECUTING, {"action": action, "summary": summary, **data})

    def _emit_action_completed(self, action: str, result: Dict[str, Any], status: str, summary: str = "") -> None:
        self._emit(
            EventType.ACTION_COMPLETED,
            {"action": action, "status": status, "summary": summary or result.get("summary", ""), "result": result},
        )

    def _emit_action_failed(self, action: str, error: Dict[str, Any], summary: str = "") -> None:
        self._emit(EventType.ACTION_FAILED, {"action": action, "summary": summary or error.get("message", ""), "error": error})

    def _emit_fields_extracted(self, category: str, fields: list[Any]) -> None:
        self._emit(EventType.FIELDS_EXTRACTED, {"fields": {"category": category, "items": fields}})

    def _emit_data_generated(self, data: Dict[str, Any]) -> None:
        self._emit(EventType.DATA_GENERATED, {"data": data})

    def _emit_artifact_created(self, path: str, kind: str, label: Optional[str] = None, meta: Optional[Dict[str, Any]] = None) -> None:
        artifact = {"path": str(path), "kind": kind, "label": label or "", "meta": meta or {}}
        self._emit(EventType.ARTIFACT_CREATED, {"artifacts": artifact})

    # ---------------- stage implementation ----------------
    def _execute_impl(self) -> Dict[str, Any]:
        raise NotImplementedError


__all__ = ["BaseStage"]
