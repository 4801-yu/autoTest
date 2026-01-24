from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from config.test_config import test_config
from utils.data.permission import PageSpec
from utils.ui.form_utils import ControlType

from .contexts.smoke_context import SmokeContext
from .events.event_bus import EventBus
from .stages.delete_stage import DeleteStage
from .stages.update_stage import UpdateStage


class FakeWaiter:
    def __init__(self) -> None:
        self.calls: List[tuple[str, int]] = []
        self.budgets: List[int] = []

    def dialog_ready(self, timeout_ms: int = 0) -> None:  # noqa: ARG002
        self.calls.append(("dialog_ready", timeout_ms))

    def dialog_gone(self, timeout_ms: int = 0) -> None:  # noqa: ARG002
        self.calls.append(("dialog_gone", timeout_ms))

    def table_ready(self, timeout_ms: int = 0) -> None:  # noqa: ARG002
        self.calls.append(("table_ready", timeout_ms))

    def loading_gone(self, timeout_ms: int = 0) -> None:  # noqa: ARG002
        self.calls.append(("loading_gone", timeout_ms))

    def refresh_complete(self, timeout_ms: int = 0) -> None:  # noqa: ARG002
        self.calls.append(("refresh_complete", timeout_ms))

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
        self.budgets.append(budget_ms)
        for _, fn, _ in checks:
            if fn():
                return True
        if fallback_checks:
            for _, fn, _ in fallback_checks:
                if fn():
                    return True
        return False

    def try_dialog_gone(self) -> bool:
        return True

    def try_table_ready(self) -> bool:
        return True

    def try_loading_gone(self) -> bool:
        return True

    def try_network_idle(self, timeout_ms: int = 0) -> bool:  # noqa: ARG002
        return True


class FakeTableUtils:
    def __init__(self, rows: List[Dict[str, Any]] | None = None) -> None:
        self.rows = rows or []

    def add_row(self, row: Dict[str, Any]) -> None:
        self.rows.insert(0, row)

    def get_rows(self, limit: int | None = None, **kwargs) -> List[Dict[str, Any]]:  # noqa: ANN003, ARG002
        if limit is None:
            return list(self.rows)
        return list(self.rows)[:limit]

    def find_row(  # noqa: ANN001, ARG002
        self,
        criteria: Dict[str, Any],
        *,
        contains: bool = False,
        limit: int | None = None,
        timeout_ms: int | None = None,
        poll_interval_ms: int | None = None,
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

    def row_count(self) -> int:
        return len(self.rows)


class FakeDialogUtils:
    def __init__(self, table: FakeTableUtils | None = None) -> None:
        self._table = table

    def current_root(self):
        return object()

    def confirm(self, text: str = "确定") -> None:  # noqa: ARG002
        if self._table and self._table.rows:
            self._table.rows.pop(0)
        return None


class FakeNotification:
    def wait_success(self, keyword: str = "成功", timeout_ms: int = 0) -> None:  # noqa: ARG002
        return None


class FakeFinder:
    class _Btn:
        def click(self) -> None:
            return None

    def button(self, text: str, root=None):  # noqa: ANN001, ARG002
        return self._Btn()


class FakeFormField:
    def __init__(self, label: str) -> None:
        self.label = label
        self.control_type = ControlType.INPUT
        self.required = False
        self.disabled = False


class FakeFormUtils:
    def extract_fields(self, root):  # noqa: ANN001, ARG002
        return [FakeFormField("名称")]

    def fill(self, root, label: str, value: Any, strict: bool = False) -> Any:  # noqa: ANN001, ARG002
        return value


@dataclass
class FakeBaseTest:
    page_url: str = "http://fake.local/page"
    waiter: FakeWaiter = field(default_factory=FakeWaiter)
    table_utils: FakeTableUtils = field(default_factory=FakeTableUtils)
    dialog_utils: FakeDialogUtils = field(default_factory=FakeDialogUtils)
    notification: FakeNotification = field(default_factory=FakeNotification)
    finder: FakeFinder = field(default_factory=FakeFinder)
    form_utils: FakeFormUtils = field(default_factory=FakeFormUtils)
    created_rows: int = 0

    def __post_init__(self) -> None:
        self.page = type("FakePage", (), {"url": self.page_url})()
        self.dialog_utils = FakeDialogUtils(self.table_utils)

    def submit_dialog(self, **kwargs):  # noqa: ANN003
        if not self.table_utils.rows:
            self.table_utils.add_row({"名称": "auto_create"})
            self.created_rows += 1
        return True, "OK"


class FastUpdateStage(UpdateStage):
    def _open_edit_dialog(self, row_index: int) -> None:  # noqa: ARG002
        return None

    def _filter_editable_fields(self, dialog_root, fields):  # noqa: ANN001
        return [(fields[0], object())]

    def _read_values(self, dialog_root, editable_fields):  # noqa: ANN001
        field = editable_fields[0][0]
        return {field.label: "old"}

    def _fill_all_fields(self, dialog_root, editable_fields, old_values):  # noqa: ANN001
        field = editable_fields[0][0]
        return {field.label: "old-U"}

    def _reopen_and_read(self, criteria, editable_fields):  # noqa: ANN001
        field = editable_fields[0][0]
        return 0, {field.label: "old-U"}

    def _verify_all_changed(self, old_values, new_values, cur_values):  # noqa: ANN001
        return {"passed": True}


def _spec(actions: List[str]) -> PageSpec:
    return PageSpec(menu_path=("系统", "菜单"), full_menu="系统-菜单", query_path="/menu", actions=actions)


def _max_wait_timeout(waiter: FakeWaiter) -> int:
    if not waiter.calls:
        return 0
    return max(timeout for _, timeout in waiter.calls)


def test_delete_stage_creates_when_empty_and_short_waits() -> None:
    base = FakeBaseTest()
    ctx = SmokeContext(base_test=base, spec=_spec(["删除"]), action_label="删除", action="DELETE")
    ctx.capabilities = {"delete": True, "batch_delete": True, "create": True}

    stage = DeleteStage()
    stage.setup(EventBus(), ctx)

    result = stage.execute()
    assert result["created_for_delete"] is True
    assert base.created_rows == 1
    assert base.table_utils.rows == []

    wait_cfg = test_config.WAIT
    allowed_budget = max(
        wait_cfg.get("submit_budget_ms", 10000),
        wait_cfg.get("delete_budget_ms", 15000),
        wait_cfg.get("delete_verify_timeout_ms", 12000),
    )
    assert base.waiter.budgets
    assert max(base.waiter.budgets) <= allowed_budget


def test_update_stage_creates_when_empty_and_short_waits() -> None:
    base = FakeBaseTest()
    ctx = SmokeContext(base_test=base, spec=_spec(["编辑"]), action_label="编辑", action="UPDATE")
    ctx.capabilities = {"update": True, "create": True}

    stage = FastUpdateStage()
    stage.setup(EventBus(), ctx)

    result = stage.execute()
    assert result["summary"] == "Update succeeded"
    assert base.table_utils.rows

    wait_cfg = test_config.WAIT
    allowed_budget = max(
        wait_cfg.get("submit_budget_ms", 10000),
        wait_cfg.get("verification_budget_ms", 20000),
    )
    assert base.waiter.budgets
    assert max(base.waiter.budgets) <= allowed_budget
