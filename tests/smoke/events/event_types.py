from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional
import time


class EventType(str, Enum):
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


@dataclass(slots=True)
class Event:
    type: EventType
    data: Dict[str, Any] = field(default_factory=dict)
    stage: Optional[str] = None
    source: Optional[str] = None
    timestamp: float = field(default_factory=time.time)


__all__ = ["EventType", "Event"]
