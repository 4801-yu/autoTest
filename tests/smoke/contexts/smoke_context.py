from __future__ import annotations

from dataclasses import dataclass, field
import time
from typing import Any, Dict, List, Optional

from utils.data.permission import PageSpec

from tests.smoke.events.event_handlers import build_error_payload


def _now_perf() -> float:
    return time.perf_counter()


@dataclass
class SmokeContext:
    base_test: Any
    spec: PageSpec
    action_label: str
    action: str
    soft_fail: bool = True

    capabilities: Dict[str, Any] = field(default_factory=dict)
    generated_data: Dict[str, Any] = field(default_factory=dict)
    verification_data: Dict[str, Any] = field(default_factory=dict)
    stage_results: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[Dict[str, Any]] = field(default_factory=list)
    artifacts: List[Dict[str, Any]] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)

    started_perf: float = field(default_factory=_now_perf)
    ended_perf: Optional[float] = None

    def add_error(self, exc: Exception | str, code: Optional[str] = None, context: Optional[Dict[str, Any]] = None) -> None:
        payload = build_error_payload(exc if isinstance(exc, Exception) else Exception(str(exc)))
        if code:
            payload["code"] = code
        if context:
            merged = dict(payload.get("context") or {})
            merged.update(context)
            payload["context"] = merged
        self.errors.append(payload)

    def add_warning(self, msg: str, context: Optional[Dict[str, Any]] = None) -> None:
        if not msg:
            return
        self.warnings.append({"message": msg, "context": context or {}})

    def add_artifact(self, path: str, kind: str, label: Optional[str] = None, meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        artifact = {"path": str(path), "kind": kind, "label": label or kind, "meta": meta or {}}
        self.artifacts.append(artifact)
        return artifact

    def set_capabilities(self, capabilities: Dict[str, Any], *, visible_buttons: Optional[List[str]] = None) -> None:
        self.capabilities = dict(capabilities or {})
        if visible_buttons:
            self.capabilities.setdefault("visible_buttons", visible_buttons)

    def set_generated_data(self, data: Dict[str, Any]) -> None:
        if not data:
            return
        self.generated_data.update(data)

    def set_verification_data(self, data: Dict[str, Any]) -> None:
        if not data:
            return
        self.verification_data.update(data)

    def record_stage_result(self, stage_name: str, result: Dict[str, Any]) -> None:
        self.stage_results[stage_name] = dict(result or {})

    def finish(self) -> None:
        if self.ended_perf is not None:
            return
        self.ended_perf = _now_perf()
        duration_ms = int((self.ended_perf - self.started_perf) * 1000)
        self.metrics["duration_ms"] = duration_ms


__all__ = ["SmokeContext"]
