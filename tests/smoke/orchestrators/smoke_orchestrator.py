from __future__ import annotations

from typing import Any, Dict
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
    "批量删除": "DELETE",
    "DELETE": "DELETE",
}


class CapabilityMissingError(RuntimeError):
    """
    Orchestrator gate error: capability missing.

    说明：
    - 不依赖项目外部错误类，避免引入路径不确定的 import
    - 提供 code/context 属性，兼容 ResultBuilder/错误收敛逻辑
    """

    def __init__(self, message: str, *, code: str, context: Dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.context = context or {}


class SmokeOrchestrator:
    def __init__(
        self,
        base_test: Any,
        *,
        event_bus: EventBus | None = None,
        stage_builder: StageBuilder | None = None,
    ) -> None:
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

        # 分两段：
        # 1) 固定先执行 navigation + capability
        # 2) 基于 capability 结果做 gate，再执行 action stages
        base_names = ["navigation", "capability"]
        base_stages = [registry[name] for name in base_names if name in registry]
        action_stages = [registry[name] for name in pipeline if name in registry and name not in base_names]

        for stage in base_stages:
            stage.setup(self.event_bus, context)

        final_status = "PASSED"
        message = "All stages completed"

        # --------------------------
        # Phase 1: navigation + capability
        # --------------------------
        for stage in base_stages:
            try:
                result = stage.execute()
                if isinstance(result, dict) and result.get("summary"):
                    message = result["summary"]
            except Exception as exc:  # noqa: BLE001
                message = str(exc)
                code = getattr(exc, "code", None)
                extra_ctx = getattr(exc, "context", None)
                context.add_error(exc, code=code, context={"stage": stage.name, **(extra_ctx or {})})
                final_status = "SOFT_FAIL" if context.soft_fail else "FAILED"
                context.end_time = time.time()
                result = ResultBuilder(context).build(final_status, message)
                self.event_bus.emit(
                    Event(
                        type=EventType.REPORT_READY,
                        data={"result": result},
                        stage="orchestrator",
                        source=self.__class__.__name__,
                    )
                )
                return result

        # --------------------------
        # Phase 2: capability gate
        # --------------------------
        try:
            self._capability_gate(context)
        except Exception as exc:  # noqa: BLE001
            message = str(exc)
            code = getattr(exc, "code", None)
            extra_ctx = getattr(exc, "context", None)
            context.add_error(exc, code=code, context={"stage": "capability_gate", **(extra_ctx or {})})
            final_status = "SOFT_FAIL" if context.soft_fail else "FAILED"
            context.end_time = time.time()
            result = ResultBuilder(context).build(final_status, message)
            self.event_bus.emit(
                Event(
                    type=EventType.REPORT_READY,
                    data={"result": result},
                    stage="orchestrator",
                    source=self.__class__.__name__,
                )
            )
            return result

        # setup action stages only after gate passed
        for stage in action_stages:
            stage.setup(self.event_bus, context)

        # --------------------------
        # Phase 3: execute action stages
        # --------------------------
        for stage in action_stages:
            try:
                result = stage.execute()
                if isinstance(result, dict) and result.get("summary"):
                    message = result["summary"]
            except Exception as exc:  # noqa: BLE001 - orchestrator 统一收敛
                message = str(exc)
                code = getattr(exc, "code", None)
                extra_ctx = getattr(exc, "context", None)
                context.add_error(exc, code=code, context={"stage": stage.name, **(extra_ctx or {})})
                final_status = "SOFT_FAIL" if context.soft_fail else "FAILED"
                break

        context.end_time = time.time()
        result = ResultBuilder(context).build(final_status, message)
        self.event_bus.emit(
            Event(
                type=EventType.REPORT_READY,
                data={"result": result},
                stage="orchestrator",
                source=self.__class__.__name__,
            )
        )
        return result

    def _capability_gate(self, context: SmokeContext) -> None:
        """
        基于 capability 探测结果决定是否继续执行 action stages。

        规则：
        - QUERY 需要 capabilities["query"] == True
        - CREATE 需要 capabilities["create"] == True
        - UPDATE 需要 capabilities["update"] == True
        - DELETE 需要 capabilities["delete"] == True

        说明：
        - gate 发生在 capability stage 执行之后
        - 缺能力时直接抛异常，由 orchestrator 统一收敛成 SOFT_FAIL / FAILED
        """
        required_key = {
            "QUERY": "query",
            "CREATE": "create",
            "UPDATE": "update",
            "DELETE": "delete",
        }.get(context.action)

        if not required_key:
            return

        caps = context.capabilities or {}
        if not caps.get(required_key, False):
            raise CapabilityMissingError(
                f"页面不具备能力: {context.action}",
                code="CAPABILITY_MISSING",
                context={
                    "action": context.action,
                    "required": required_key,
                    "capabilities": caps,
                    "url": getattr(context.base_test.page, "url", None),
                },
            )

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
