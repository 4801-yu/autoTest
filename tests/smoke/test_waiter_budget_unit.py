from __future__ import annotations

from typing import Any

from utils.reports.report_context import ReportContext
from utils.ui.waiter import Waiter


class FakePage:
    def __init__(self, url: str = "http://fake.local/page") -> None:
        self.url = url


class FakeFinder:
    pass


class FakeProbe:
    def locate_table_root(self):  # noqa: ANN001
        return None


def _report_ctx() -> ReportContext:
    return ReportContext(work_id="w1", test_id="t1", nodeid="node1")


def test_wait_with_budget_early_exit_records_success() -> None:
    report = _report_ctx()
    waiter = Waiter(FakePage(), FakeFinder(), FakeProbe(), report=report)
    hit = {"value": False}

    def _never() -> bool:
        return False

    def _hit() -> bool:
        hit["value"] = True
        return True

    ok = waiter.wait_with_budget(
        500,
        checks=[
            ("never", _never, None),
            ("hit", _hit, {"marker": "ok"}),
        ],
        poll_ms=50,
        reason="budget early exit",
        name="wait.budget.early",
    )

    assert ok is True
    assert hit["value"] is True
    assert report.wait_records
    record = report.wait_records[-1]
    assert record["result"] == "success"
    assert record["detail"].get("hit") == "hit"


def test_wait_with_budget_timeout_records_diagnostics() -> None:
    report = _report_ctx()
    page = FakePage(url="http://fake.local/timeout")
    waiter = Waiter(page, FakeFinder(), FakeProbe(), report=report)

    ok = waiter.wait_with_budget(
        200,
        checks=[("never", lambda: False, {"marker": "nope"})],
        poll_ms=50,
        reason="budget timeout",
        name="wait.budget.timeout",
    )

    assert ok is False
    record = report.wait_records[-1]
    assert record["result"] == "timeout"
    assert record["url"] == "http://fake.local/timeout"
