from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional


class EventType(str, Enum):
    """Smoke pipeline event types."""

    STAGE_STARTED = "STAGE_STARTED"
    STAGE_ENDED = "STAGE_ENDED"

    NAVIGATION_STARTED = "NAVIGATION_STARTED"
    NAVIGATION_COMPLETED = "NAVIGATION_COMPLETED"
    NAVIGATION_FAILED = "NAVIGATION_FAILED"

    CAPABILITIES_PROBED = "CAPABILITIES_PROBED"

    ACTION_EXECUTING = "ACTION_EXECUTING"
    ACTION_COMPLETED = "ACTION_COMPLETED"
    ACTION_FAILED = "ACTION_FAILED"

    DATA_GENERATED = "DATA_GENERATED"
    FIELDS_EXTRACTED = "FIELDS_EXTRACTED"

    VERIFICATION_STARTED = "VERIFICATION_STARTED"
    VERIFICATION_COMPLETED = "VERIFICATION_COMPLETED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"

    ARTIFACT_CREATED = "ARTIFACT_CREATED"
    REPORT_READY = "REPORT_READY"


def utc_now_iso() -> str:
    """Return an ISO8601 timestamp in UTC."""
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class Event:
    """Event payload passed through the smoke event bus."""

    type: EventType
    data: Dict[str, Any] = field(default_factory=dict)
    stage: Optional[str] = None
    source: str = ""
    timestamp: str = field(default_factory=utc_now_iso)


__all__ = ["EventType", "Event", "utc_now_iso"]
