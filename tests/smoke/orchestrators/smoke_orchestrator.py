from __future__ import annotations

from typing import Any, Dict, Tuple
import time

from ..contexts.result_builder import ResultBuilder
from ..contexts.smoke_context import SmokeContext
from ..events.event_types import Event, EventType
from ..events.event_bus import EventBus
from .stage_builder import StageBuilder

_ACTION_ALIASES = {
    "查询": "QUERY",
    "搜索": "QUERY",
    "QUERY": "QUERY",
    "新增": "CREATE",
    "创建": "CREATE",
    "CREATE": "CREATE",
    "编辑": "UPDATE",
    "修改": "UPDATE",
    "更新": "UPDATE",
    "UPDATE": "UPDATE",
    "删除": "DELETE",
    "移除": "DELETE",
    "DELETE": "DELETE",
}


class SmokeOrchestrator:
    def __init__(self, base_test: Any, *, event_bus: EventBus | None = None, stage_builder: StageBuilder | None = None) -> None:
        self.base_test = base_test
        self.event_bus = event_bus or EventBus()
        self.stage_builder = stage_builder or StageBuilder()

    def execute(self, spec, action_label: str, *, soft_fail: bool = False) -> Dict[str, Any]:
        action = self._normalize_action(action_label)
        context = SmokeContext(
            base_test=self.base_test,
            spec=spec,
            action_label=action_label,
            action=action,
            soft_fail=soft_fail,
        )
        context.start_time = time.time()

        self._bind_context_listeners(context)

        pipeline = self.stage_builder.build_pipeline(action)
        registry = self.stage_builder.build_stage_registry()
        missing = [name for name in pipeline if name not in registry]
        for name in missing:
            context.add_warning(f"Stage not registered: {name}", {"stage": name})
        stages = [registry[name] for name in pipeline if name in registry]

        for stage in stages:
            stage.setup(self.event_bus, context)

        final_status = "PASSED"
        message = "All stages completed"

        for stage in stages:
            try:
                result = stage.execute()
                if result.get("summary"):
                    message = result["summary"]
            except Exception as exc:  # noqa: BLE001 - orchestrator 统一收敛
                message = str(exc)
                code = getattr(exc, "code", None)
                context.add_error(exc, code=code, context={"stage": stage.name})
                final_status = "SOFT_FAIL" if context.soft_fail else "FAILED"
                break

        context.end_time = time.time()
        result = ResultBuilder(context).build(final_status, message)
        self.event_bus.emit(Event(type=EventType.REPORT_READY, data={"result": result}, stage="orchestrator", source=self.__class__.__name__))
        return result

    def _bind_context_listeners(self, context: SmokeContext) -> None:
        def on_artifact(event: Event) -> None:
            artifacts = event.data.get("artifacts") if isinstance(event.data, dict) else None
            if isinstance(artifacts, dict) and artifacts.get("path"):
                context.add_artifact(
                    artifacts.get("path", ""),
                    artifacts.get("kind", "artifact"),
                    label=artifacts.get("label"),
                    meta=artifacts.get("meta"),
                )

        self.event_bus.subscribe(EventType.ARTIFACT_CREATED, on_artifact)

    def _normalize_action(self, action_label: str) -> str:
        raw = (action_label or "").strip()
        if not raw:
            return "QUERY"
        upper = raw.upper()
        return _ACTION_ALIASES.get(raw, _ACTION_ALIASES.get(upper, upper))


__all__ = ["SmokeOrchestrator"]
