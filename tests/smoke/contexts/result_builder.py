from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional

from tests.smoke.events.event_handlers import (
    FINAL_FAILED,
    FINAL_PASSED,
    FINAL_SOFT_FAIL,
    normalize_final_status,
)
from .smoke_context import SmokeContext


KEY_PATTERNS = ("编码", "名称", "单号", "编号", "code", "name")


def _menu_list(menu_path: Iterable[str]) -> List[str]:
    return [item for item in menu_path if item]


def _collect_stage_metrics(stage_results: Mapping[str, Mapping[str, Any]]) -> List[Dict[str, Any]]:
    metrics: List[Dict[str, Any]] = []
    for stage_name, stage_data in stage_results.items():
        metrics.append(
            {
                "stage": stage_name,
                "status": stage_data.get("status", ""),
                "duration_ms": stage_data.get("duration_ms", 0),
                "summary": stage_data.get("summary", ""),
            }
        )
    return metrics


def _first_criteria(context: SmokeContext) -> Dict[str, Any]:
    if isinstance(context.generated_data.get("criteria"), Mapping):
        return dict(context.generated_data["criteria"])

    for stage_data in context.stage_results.values():
        criteria = stage_data.get("criteria")
        if isinstance(criteria, Mapping) and criteria:
            return dict(criteria)
    return {}


def _primary_keys(context: SmokeContext, criteria: Mapping[str, Any]) -> List[Dict[str, str]]:
    keys = context.generated_data.get("primary_keys")
    if isinstance(keys, list) and keys:
        return [
            {"key": str(item.get("key")), "value": str(item.get("value"))}
            for item in keys[:3]
            if item and item.get("key") is not None
        ]

    picked: List[Dict[str, str]] = []
    for key, value in criteria.items():
        key_str = str(key)
        if not value:
            continue
        if any(pattern in key_str for pattern in KEY_PATTERNS):
            picked.append({"key": key_str, "value": str(value)})
    if not picked and criteria:
        first_key = next(iter(criteria))
        picked.append({"key": str(first_key), "value": str(criteria[first_key])})
    return picked[:3]


@dataclass
class ResultBuilder:
    """Build a stable smoke result schema from context + stage data."""

    def build(
        self,
        context: SmokeContext,
        *,
        final_status: str,
        message: Optional[str] = None,
    ) -> Dict[str, Any]:
        context.finish()
        normalized_status = normalize_final_status(final_status)

        criteria = _first_criteria(context)
        primary_keys = _primary_keys(context, criteria)
        stage_metrics = _collect_stage_metrics(context.stage_results)

        if not message:
            if normalized_status == FINAL_PASSED:
                message = "Pipeline completed successfully"
            elif context.errors:
                message = context.errors[0].get("message", "Pipeline failed")
            elif normalized_status == FINAL_SOFT_FAIL:
                message = "Pipeline stopped with soft failure"
            else:
                message = "Pipeline failed"

        result = {
            "action": context.action,
            "final_status": normalized_status,
            "message": message,
            "spec": {
                "menu_path": _menu_list(context.spec.menu_path),
                "query_path": context.spec.query_path,
                "full_menu": context.spec.full_menu,
                "actions": list(context.spec.actions),
            },
            "capabilities": dict(context.capabilities),
            "stage_results": dict(context.stage_results),
            "generated_data": dict(context.generated_data),
            "criteria": criteria,
            "primary_keys": primary_keys,
            "metrics": {
                "duration_ms": context.metrics.get("duration_ms", 0),
                "stages": stage_metrics,
            },
            "artifacts": [
                {"path": item.get("path", ""), "kind": item.get("kind", ""), "label": item.get("label", "")}
                for item in context.artifacts
            ],
            "errors": list(context.errors),
            "warnings": list(context.warnings),
        }

        return result


__all__ = ["ResultBuilder"]
