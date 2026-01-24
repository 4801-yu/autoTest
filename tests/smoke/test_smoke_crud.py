from __future__ import annotations

import warnings
from typing import List, Tuple

import pytest

from tests.test_base import BaseTest
from utils.data import data_registry
from utils.data.permission import PageSpec
from utils.helpers import write_json

from .events.event_bus import EventBus
from .orchestrators.smoke_orchestrator import SmokeOrchestrator
from .reporting.auto_reporter import AutoReporter
from .reporting.evidence_collector import EvidenceCollector


def _load_specs() -> List[PageSpec]:
    return data_registry.permission.pages()


def _action_cases() -> List[Tuple[PageSpec, str]]:
    cases: List[Tuple[PageSpec, str]] = []
    for spec in _load_specs():
        actions = list(spec.actions or []) or ["查询"]
        for action in actions:
            cases.append((spec, action))
    return cases


def _case_id(case: Tuple[PageSpec, str]) -> str:
    spec, action = case
    menu = " > ".join(spec.menu_path)
    return f"{menu} :: {action}"


class TestSmokeCrud(BaseTest):
    LOGIN_REQUIRED = False

    @pytest.mark.parametrize("case", _action_cases(), ids=_case_id)
    def test_smoke_action(self, case: Tuple[PageSpec, str], report_ctx):
        spec, action = case

        display_name = " > ".join(spec.menu_path)
        report_ctx.set_display_name(display_name)
        report_ctx.set_action(action)

        event_bus = EventBus()
        AutoReporter(report_ctx).connect(event_bus)
        EvidenceCollector(self, report_ctx, event_bus).connect()

        orchestrator = SmokeOrchestrator(self, event_bus=event_bus)
        result = orchestrator.execute(spec, action, soft_fail=True)

        report_ctx.ensure_artifacts_dir()
        result_path = report_ctx.artifacts_dir / "result.json"
        write_json(result_path, result)
        report_ctx.add_artifact(result_path, kind="result", label="result.json")
        result.setdefault("artifacts", []).append({"path": str(result_path), "kind": "result", "label": "result.json"})

        final_status = result.get("final_status")
        if final_status == "FAILED":
            pytest.fail(f"{display_name}::{action} failed: {result.get('errors')}")
        if final_status == "SOFT_FAIL":
            warnings.warn(f"SOFT_FAIL: {display_name}::{action} -> {result.get('errors')}")
