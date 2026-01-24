from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from utils.data.permission import PageSpec

from .events.event_bus import EventBus
from .orchestrators.smoke_orchestrator import SmokeOrchestrator


class FakeLocator:
    def __init__(self, texts: List[str]) -> None:
        self._texts = texts

    def count(self) -> int:
        return len(self._texts)

    def all_text_contents(self) -> List[str]:
        return list(self._texts)


class FakePage:
    def __init__(self, buttons: List[str]) -> None:
        self.url = "http://fake.local/page"
        self._buttons = buttons

    def locator(self, selector: str) -> FakeLocator:
        if "button" in selector:
            return FakeLocator(self._buttons)
        return FakeLocator([])


class FakeWaiter:
    def page_ready(self, timeout_ms: int = 0) -> None:  # noqa: ARG002
        return None

    def table_ready(self, timeout_ms: int = 0) -> None:  # noqa: ARG002
        return None

    def dialog_ready(self, timeout_ms: int = 0):  # noqa: ANN001, ARG002
        return None

    def loading_gone(self, timeout_ms: int = 0) -> None:  # noqa: ARG002
        return None

    def refresh_complete(self, timeout_ms: int = 0) -> None:  # noqa: ARG002
        return None

    def wait_with_budget(  # noqa: ANN001
        self,
        budget_ms: int,
        *,
        checks,
        poll_ms: int = 200,  # noqa: ARG002
        fast_ms: int | None = None,  # noqa: ARG002
        fallback_checks=None,  # noqa: ANN001
        reason: str = "",  # noqa: ARG002
        name: str = "wait.with_budget",  # noqa: ARG002
        detail=None,  # noqa: ANN001
    ) -> bool:
        for _, fn, _ in checks:
            if fn():
                return True
        if fallback_checks:
            for _, fn, _ in fallback_checks:
                if fn():
                    return True
        return True

    def try_table_ready(self) -> bool:
        return True


class FakeQueryPanel:
    def get_query_titles(self) -> List[Dict[str, str]]:
        return [{"label": "名称", "control_type": "input"}]

    def fill_and_assert(self, query_fields, *, table=None, **kwargs):  # noqa: ANN001, ARG002
        return [{"field": "名称", "picked_value": "demo", "passed": True, "rows_checked": 1, "error": ""}]


class FakeTableUtils:
    def __init__(self) -> None:
        self._rows = [{"名称": "demo"}]

    def get_rows(self, limit: int | None = None, **kwargs):  # noqa: ANN003, ARG002
        if limit is None:
            return list(self._rows)
        return list(self._rows)[:limit]

    def find_row(  # noqa: ARG002
        self,
        criteria: Dict[str, Any],
        *,
        contains: bool = False,
        limit: int | None = None,
        timeout_ms: int = 0,
        poll_interval_ms: int = 0,
    ):
        if not criteria:
            return None
        rows = self.get_rows(limit=limit)
        if not rows:
            return None
        return 0, rows[0]

    def click_row_action(self, index: int, action_text: str) -> None:  # noqa: ARG002
        return None

    def toggle_row_checkbox(self, index: int, checked: bool = True) -> None:  # noqa: ARG002
        return None

    def select_row_checkbox(self, index: int) -> None:  # noqa: ARG002
        return None


class FakeDialogUtils:
    def current_root(self):
        return None


class FakeFormUtils:
    def extract_fields(self, root):  # noqa: ANN001, ARG002
        return []


class FakeNotification:
    def wait_success(self, keyword: str = "成功", timeout_ms: int = 0) -> None:  # noqa: ARG002
        return None


class FakeFinder:
    class _Btn:
        def click(self) -> None:
            return None

    def button(self, text: str):  # noqa: ANN001, ARG002
        return self._Btn()


@dataclass
class FakeBaseTest:
    buttons: List[str]
    page: FakePage = field(init=False)
    waiter: FakeWaiter = field(default_factory=FakeWaiter)
    query_panel: FakeQueryPanel = field(default_factory=FakeQueryPanel)
    table_utils: FakeTableUtils = field(default_factory=FakeTableUtils)
    dialog_utils: FakeDialogUtils = field(default_factory=FakeDialogUtils)
    form_utils: FakeFormUtils = field(default_factory=FakeFormUtils)
    notification: FakeNotification = field(default_factory=FakeNotification)
    finder: FakeFinder = field(default_factory=FakeFinder)

    def __post_init__(self) -> None:
        self.page = FakePage(self.buttons)

    def navigate_to(self, menu_path, query_path=None, retries: int = 2):  # noqa: ANN001, ARG002
        self.page.url = f"http://fake.local/{'/'.join(menu_path)}"
        return True

    def submit_dialog(self, **kwargs):  # noqa: ANN003, ARG002
        return True, "OK"


def _spec(actions: List[str]) -> PageSpec:
    return PageSpec(menu_path=("系统", "菜单"), full_menu="系统-菜单", query_path="/menu", actions=actions)


def test_orchestrator_query_pipeline_passes() -> None:
    base_test = FakeBaseTest(buttons=["查询", "新增", "删除", "编辑"])
    orchestrator = SmokeOrchestrator(base_test, event_bus=EventBus())

    result = orchestrator.execute(_spec(["查询"]), "查询", soft_fail=False)

    assert result["final_status"] == "PASSED"
    # query stage 应该存在（说明通过 gate 并进入 action stages）
    assert "query" in result["stage_results"]
    # capability stage 也应存在
    assert "capability" in result["stage_results"]


def test_orchestrator_soft_fail_on_missing_capability() -> None:
    base_test = FakeBaseTest(buttons=["新增"])  # 无查询能力
    orchestrator = SmokeOrchestrator(base_test, event_bus=EventBus())

    result = orchestrator.execute(_spec(["查询"]), "查询", soft_fail=True)

    assert result["final_status"] == "SOFT_FAIL"
    assert result["errors"]

    # 关键：缺 capability 时不应该继续执行 query stage
    assert "capability" in result["stage_results"]
    assert "query" not in result["stage_results"]


def test_orchestrator_gate_blocks_delete_stage() -> None:
    base_test = FakeBaseTest(buttons=["查询"])  # 无删除能力
    orchestrator = SmokeOrchestrator(base_test, event_bus=EventBus())

    result = orchestrator.execute(_spec(["删除"]), "删除", soft_fail=True)

    assert result["final_status"] == "SOFT_FAIL"
    assert "capability" in result["stage_results"]
    assert "delete" not in result["stage_results"]


def test_orchestrator_gate_blocks_update_stage() -> None:
    base_test = FakeBaseTest(buttons=["查询"])  # 无编辑能力
    orchestrator = SmokeOrchestrator(base_test, event_bus=EventBus())

    result = orchestrator.execute(_spec(["编辑"]), "编辑", soft_fail=True)

    assert result["final_status"] == "SOFT_FAIL"
    assert "capability" in result["stage_results"]
    assert "update" not in result["stage_results"]
