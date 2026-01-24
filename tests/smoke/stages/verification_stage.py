from __future__ import annotations

from typing import Any, Dict, Optional

from utils.helpers import ActionFailedError

from tests.smoke.events.event_handlers import STATUS_PASS, build_error_payload
from tests.smoke.events.event_types import EventType

from .base_stage import BaseStage


ACTION_STAGE_MAP = {
    "CREATE": "create",
    "UPDATE": "update",
    "DELETE": "delete",
}


class VerificationStage(BaseStage):
    name = "verification"
    description = "Verify action result against table state"

    def _execute_impl(self) -> Dict[str, Any]:
        assert self.context is not None
        base_test = self.context.base_test
        action = self.context.action
        action_stage = ACTION_STAGE_MAP.get(action)
        action_result = self.context.stage_results.get(action_stage or "", {})

        criteria = action_result.get("criteria") or self.context.generated_data.get("criteria") or {}
        if not criteria:
            raise ActionFailedError(
                "Verification criteria missing",
                code="VERIFICATION_CRITERIA_MISSING",
                context={"action": action},
                url=base_test.page.url,
            )

        self._emit(EventType.VERIFICATION_STARTED, {"action": action, "criteria": criteria})

        try:
            result = self._verify(action, criteria, action_result)
            self._emit(EventType.VERIFICATION_COMPLETED, {"action": action, "criteria": criteria, **result})
            return result
        except Exception as exc:
            error = build_error_payload(exc)
            self._emit(EventType.VERIFICATION_FAILED, {"action": action, "criteria": criteria, "error": error})
            raise

    def _verify(self, action: str, criteria: Dict[str, Any], action_result: Dict[str, Any]) -> Dict[str, Any]:
        assert self.context is not None
        base_test = self.context.base_test

        if action == "DELETE":
            base_test.table_utils.assert_row_not_exists(criteria, contains=True, limit=150)
            result = {"status": STATUS_PASS, "summary": "Deletion verified"}
            self.context.set_verification_data(result)
            return result

        row_index = base_test.table_utils.find_row(criteria, contains=True, limit=150)
        if row_index is None:
            raise ActionFailedError(
                "Verification row not found",
                code="VERIFICATION_ROW_NOT_FOUND",
                context={"criteria": criteria},
                url=base_test.page.url,
            )

        if action == "UPDATE":
            changes = action_result.get("changes") or self.context.generated_data.get("update_changes") or {}
            if not changes:
                raise ActionFailedError(
                    "Update changes missing",
                    code="VERIFICATION_CHANGES_MISSING",
                    context={},
                    url=base_test.page.url,
                )
            base_test.table_utils.assert_row_values(row_index, changes, contains=True)
            summary = f"Update verified on row index={row_index}"
        else:
            summary = f"Row exists at index={row_index}"

        row_snapshot = base_test.table_utils.get_row(row_index, limit=200)
        result = {
            "status": STATUS_PASS,
            "row_index": row_index,
            "row_snapshot": row_snapshot,
            "summary": summary,
        }
        self.context.set_verification_data(result)
        return result
