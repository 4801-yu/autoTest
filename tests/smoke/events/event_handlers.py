from __future__ import annotations

from typing import Any, Dict, Optional
import traceback

from utils.helpers import UIAutomationError


def build_error_payload(exc: Exception, *, default_code: str = "UNEXPECTED_ERROR") -> Dict[str, Any]:
    """将异常统一映射为事件 error 结构。"""
    if isinstance(exc, UIAutomationError):
        return {
            "message": exc.message,
            "code": exc.code or default_code,
            "context": exc.context or {},
            "trace": traceback.format_exc(),
        }
    return {
        "message": str(exc),
        "code": default_code,
        "context": {},
        "trace": traceback.format_exc(),
    }


def stage_summary(stage_name: str, status: str, summary: str) -> str:
    return f"[{stage_name}] {status}: {summary}".strip()


__all__ = ["build_error_payload", "stage_summary"]
