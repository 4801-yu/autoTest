from __future__ import annotations

import warnings
from typing import List

import pytest

from tests.test_base import BaseTest
from utils.data.permission import PageSpec
from utils.data import data_registry
from utils.helpers import write_json
from utils.logger import get_logger

from tests.smoke.events.event_bus import EventBus
from tests.smoke.events.event_types import Event, EventType
from tests.smoke.orchestrators.smoke_orchestrator import SmokeOrchestrator
from tests.smoke.reporting.auto_reporter import AutoReporter
from tests.smoke.reporting.evidence_collector import EvidenceCollector
from tests.smoke.stages.helpers import normalize_action

logger = get_logger("SmokeCRUD")


def _load_specs() -> List[PageSpec]:
    return data_registry.permission.pages()


def _action_params() -> List:
    params: List = []
    for spec in _load_specs():
        actions = spec.actions or []
        for action in actions:
            params.append(
                pytest.param(
                    spec,
                    action,
                    id=f"{' > '.join(spec.menu_path)} [{normalize_action(action)}]",
                )
            )
    return params


class TestSmokeCrud(BaseTest):
    """声明式 smoke：每个 action 独立用例，事件驱动报告。"""

    LOGIN_REQUIRED = False

    @pytest.mark.parametrize("spec,action", _action_params())
    def test_smoke_action(self, spec: PageSpec, action: str, report_ctx):
        report_ctx.set_display_name(" > ".join(spec.menu_path))

        event_bus = EventBus()
        AutoReporter(report_ctx).connect(event_bus)
        EvidenceCollector(self, report_ctx, event_bus).connect()

        orchestrator = SmokeOrchestrator(self, event_bus=event_bus)
        result = orchestrator.execute(spec, action, soft_fail=True)

        report_ctx.ensure_artifacts_dir()
        action_norm = result.get("action", normalize_action(action))
        result_path = report_ctx.artifacts_dir / f"result_{action_norm.lower()}.json"
        write_json(result_path, result)
        event_bus.emit(
            Event(
                type=EventType.ARTIFACT_CREATED,
                stage="test",
                source="test_smoke_action",
                data={
                    "stage_name": "test",
                    "artifacts": {
                        "path": str(result_path),
                        "kind": "result_json",
                        "label": f"result_{action_norm}",
                        "meta": {"final_status": result.get("final_status")},
                    },
                },
            )
        )

        final_status = result.get("final_status")
        if final_status == "FAILED":
            pytest.fail(result.get("message") or f"Smoke action failed: {action_norm}")
        if final_status == "SOFT_FAIL":
            warnings.warn(result.get("message") or f"Smoke action soft-failed: {action_norm}")
            logger.warning("Smoke action soft-failed: %s", action_norm)
