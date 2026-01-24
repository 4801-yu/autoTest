from __future__ import annotations

from typing import Any, Dict, Optional

from utils.data.permission import PageSpec
from utils.logger import get_logger

from tests.smoke.contexts.result_builder import ResultBuilder
from tests.smoke.contexts.smoke_context import SmokeContext
from tests.smoke.events.event_bus import EventBus
from tests.smoke.events.event_handlers import FINAL_FAILED, FINAL_PASSED, FINAL_SOFT_FAIL
from tests.smoke.events.event_types import Event, EventType
from tests.smoke.stages.helpers import normalize_action

from .stage_builder import StageBuilder

logger = get_logger("SmokeOrchestrator")


class SmokeOrchestrator:
    """Event-driven smoke pipeline orchestrator."""

    def __init__(self, base_test: Any, event_bus: Optional[EventBus] = None) -> None:
        self.base_test = base_test
        self.event_bus = event_bus or EventBus()
        self.stage_builder = StageBuilder()
        self.result_builder = ResultBuilder()

    def execute(self, spec: PageSpec, action: str, *, soft_fail: bool = True) -> Dict[str, Any]:
        action_norm = normalize_action(action)
        context = SmokeContext(
            base_test=self.base_test,
            spec=spec,
            action_label=action,
            action=action_norm,
            soft_fail=soft_fail,
        )

        pipeline = self.stage_builder.build(action_norm)
        logger.info("Smoke pipeline start: action=%s stages=%s", action_norm, [stage.name for stage in pipeline])

        final_status = FINAL_PASSED
        final_message = ""

        for stage in pipeline:
            stage.setup(self.event_bus, context)
            try:
                stage.execute()
            except Exception as exc:
                context.add_error(exc, context={"stage": stage.name, "action": action_norm})
                final_status = FINAL_SOFT_FAIL if context.soft_fail else FINAL_FAILED
                final_message = str(exc)
                logger.exception("Stage failed: %s", stage.name)
                break

        result = self.result_builder.build(context, final_status=final_status, message=final_message or None)
        self.event_bus.emit(
            Event(
                type=EventType.REPORT_READY,
                stage="orchestrator",
                source=self.__class__.__name__,
                data={
                    "stage_name": "orchestrator",
                    "status": result.get("final_status", ""),
                    "summary": result.get("message", ""),
                    "result": result,
                },
            )
        )
        logger.info("Smoke pipeline finished: action=%s status=%s", action_norm, result.get("final_status"))
        return result
