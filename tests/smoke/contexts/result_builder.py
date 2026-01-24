from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List
import time

from .smoke_context import SmokeContext


@dataclass
class ResultBuilder:
    context: SmokeContext

    def build(self, final_status: str, message: str) -> Dict[str, Any]:
        ctx = self.context
        if not ctx.end_time:
            ctx.end_time = time.time()
        duration_ms = int(max(0.0, ctx.end_time - ctx.start_time) * 1000)

        criteria = ctx.verification_data.get("criteria", {}) if ctx.verification_data else {}
        primary_keys = self._primary_keys(criteria)

        stage_metrics: List[Dict[str, Any]] = []
        for name, record in ctx.stage_results.items():
            stage_metrics.append(
                {
                    "name": name,
                    "status": record.get("status", "UNKNOWN"),
                    "duration_ms": record.get("duration_ms", 0),
                }
            )

        wait_summary = {}
        report_ctx = getattr(ctx.base_test, "report_ctx", None)
        if report_ctx is not None and hasattr(report_ctx, "summarize_waits"):
            try:
                wait_summary = report_ctx.summarize_waits()
            except Exception:
                wait_summary = {}

        return {
            "action": ctx.action,
            "final_status": final_status,
            "message": message,
            "spec": {
                "menu_path": list(ctx.spec.menu_path),
                "query_path": ctx.spec.query_path,
                "full_menu": ctx.spec.full_menu,
                "actions": list(ctx.spec.actions),
            },
            "capabilities": ctx.capabilities,
            "stage_results": ctx.stage_results,
            "generated_data": ctx.generated_data,
            "criteria": criteria,
            "primary_keys": primary_keys,
            "metrics": {"duration_ms": duration_ms, "stages": stage_metrics},
            "wait_summary": wait_summary,
            "artifacts": [self._artifact_view(a) for a in ctx.artifacts],
            "errors": ctx.errors,
            "warnings": ctx.warnings,
        }

    def _primary_keys(self, criteria: Dict[str, Any]) -> List[Dict[str, str]]:
        explicit = self.context.generated_data.get("primary_keys")
        if isinstance(explicit, list) and explicit:
            return [
                {"key": str(item.get("key")), "value": str(item.get("value"))}
                for item in explicit[:3]
                if isinstance(item, dict) and item.get("key")
            ]

        keys: List[Dict[str, str]] = []
        for k, v in (criteria or {}).items():
            if v in (None, ""):
                continue
            keys.append({"key": str(k), "value": str(v)})
            if len(keys) >= 3:
                break
        return keys

    @staticmethod
    def _artifact_view(artifact: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "path": artifact.get("path", ""),
            "kind": artifact.get("kind", ""),
            "label": artifact.get("label", ""),
        }


__all__ = ["ResultBuilder"]
