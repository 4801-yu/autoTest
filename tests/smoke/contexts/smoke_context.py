from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import time

from utils.data.permission import PageSpec

from ..events.event_handlers import build_error_payload


@dataclass
class SmokeContext:
    base_test: Any
    spec: PageSpec
    action_label: str
    action: str
    soft_fail: bool = False

    capabilities: Dict[str, Any] = field(default_factory=dict)
    generated_data: Dict[str, Any] = field(default_factory=dict)
    verification_data: Dict[str, Any] = field(default_factory=dict)
    stage_results: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[Dict[str, Any]] = field(default_factory=list)
    artifacts: List[Dict[str, Any]] = field(default_factory=list)

    start_time: float = field(default_factory=time.time)
    end_time: float = 0.0

    def add_error(self, exc: Exception | str, code: Optional[str] = None, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if isinstance(exc, str):
            payload: Dict[str, Any] = {"message": exc, "code": code or "ERROR", "context": context or {}}
        else:
            payload = build_error_payload(exc, default_code=code or "UNEXPECTED_ERROR")
            if context:
                payload["context"] = {**(payload.get("context") or {}), **context}
            if code:
                payload["code"] = code
        self.errors.append(payload)
        return payload

    def add_warning(self, msg: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = {"message": msg, "context": context or {}}
        self.warnings.append(payload)
        return payload

    def add_artifact(self, path: str, kind: str, label: Optional[str] = None, meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        artifact = {"path": str(path), "kind": kind, "label": label or "", "meta": meta or {}}
        self.artifacts.append(artifact)
        return artifact

    def set_capabilities(self, capabilities: Dict[str, Any]) -> None:
        self.capabilities = dict(capabilities or {})

    def set_generated_data(self, data: Dict[str, Any]) -> None:
        if not data:
            return
        self.generated_data.update(data)


__all__ = ["SmokeContext"]
