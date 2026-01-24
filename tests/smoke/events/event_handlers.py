from __future__ import annotations

from dataclasses import asdict, is_dataclass
import traceback
from typing import Any, Dict, Iterable, List, Mapping, Optional

from utils.helpers import UIAutomationError


STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_SOFT_FAIL = "SOFT_FAIL"

FINAL_PASSED = "PASSED"
FINAL_FAILED = "FAILED"
FINAL_SOFT_FAIL = "SOFT_FAIL"


def normalize_stage_status(status: Optional[str]) -> str:
    if not status:
        return STATUS_PASS
    upper = status.upper()
    if upper in {STATUS_PASS, "PASSED", "SUCCESS"}:
        return STATUS_PASS
    if upper in {STATUS_SOFT_FAIL, "SOFTFAIL", "SOFT_FAILED"}:
        return STATUS_SOFT_FAIL
    return STATUS_FAIL


def normalize_final_status(status: Optional[str]) -> str:
    if not status:
        return FINAL_PASSED
    upper = status.upper()
    if upper in {FINAL_PASSED, STATUS_PASS, "SUCCESS"}:
        return FINAL_PASSED
    if upper in {FINAL_SOFT_FAIL, STATUS_SOFT_FAIL}:
        return FINAL_SOFT_FAIL
    return FINAL_FAILED


def build_error_payload(exc: Exception) -> Dict[str, Any]:
    trace = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    if isinstance(exc, UIAutomationError):
        return {
            "message": exc.message,
            "code": exc.code,
            "context": exc.context,
            "url": exc.url,
            "trace": trace,
        }
    return {"message": str(exc), "code": type(exc).__name__.upper(), "context": {}, "trace": trace}


def as_dict(data: Any) -> Dict[str, Any]:
    if data is None:
        return {}
    if isinstance(data, Mapping):
        return dict(data)
    if is_dataclass(data):
        return asdict(data)
    return {"value": data}


def summarize_records(records: Iterable[Mapping[str, Any]], *, max_items: int = 3) -> List[Dict[str, Any]]:
    summary: List[Dict[str, Any]] = []
    for idx, item in enumerate(records):
        if idx >= max_items:
            break
        summary.append(dict(item))
    return summary


def first_non_empty(mapping: Mapping[str, Any], keys: Iterable[str]) -> Optional[Any]:
    for key in keys:
        value = mapping.get(key)
        if value not in (None, ""):
            return value
    return None


__all__ = [
    "STATUS_PASS",
    "STATUS_FAIL",
    "STATUS_SOFT_FAIL",
    "FINAL_PASSED",
    "FINAL_FAILED",
    "FINAL_SOFT_FAIL",
    "normalize_stage_status",
    "normalize_final_status",
    "build_error_payload",
    "as_dict",
    "summarize_records",
    "first_non_empty",
]
