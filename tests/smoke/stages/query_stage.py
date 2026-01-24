from __future__ import annotations

from typing import Any, Dict, List

from utils.helpers import ActionFailedError, AssertionFailedError

from tests.smoke.events.event_handlers import STATUS_FAIL, STATUS_PASS, build_error_payload

from .base_stage import BaseStage
from .helpers import to_field_items


class QueryStage(BaseStage):
    name = "query"
    description = "Execute declarative query validation"

    def _execute_impl(self) -> Dict[str, Any]:
        assert self.context is not None
        base_test = self.context.base_test
        capabilities = self.context.capabilities or {}

        if capabilities.get("query") is False:
            raise ActionFailedError(
                "Query capability missing",
                code="CAPABILITY_MISSING",
                context={"capabilities": capabilities},
                url=base_test.page.url,
            )

        titles = base_test.query_panel.get_query_titles()
        field_items = to_field_items(titles)
        self._emit_fields_extracted("query", field_items)

        self._emit_action_executing("QUERY", fields=field_items)

        try:
            records: List[Dict[str, Any]] = base_test.query_panel.fill_and_assert(
                titles,
                table=base_test.table_utils,
            )
        except (AssertionFailedError, ActionFailedError) as exc:
            error_payload = build_error_payload(exc)
            self._emit_action_failed("QUERY", error_payload)
            raise

        total_checked = len(records)
        passed_count = sum(1 for record in records if record.get("passed"))
        failed_fields = [record.get("field", "") for record in records if not record.get("passed")]
        failed_count = len(failed_fields)

        sample_rows: List[Dict[str, Any]] = []
        try:
            sample_rows = base_test.table_utils.get_rows(limit=20)
        except Exception:
            sample_rows = []

        status = STATUS_PASS if failed_count == 0 else STATUS_FAIL
        result = {
            "total_checked": total_checked,
            "passed_count": passed_count,
            "failed_count": failed_count,
            "failed_fields": failed_fields,
            "records": records,
            "sample_rows": sample_rows[:5],
            "summary": f"Query fields checked={total_checked}, failed={failed_count}",
        }

        self.context.set_generated_data({"query_records": records, "query_rows": sample_rows})
        self._emit_action_completed("QUERY", result=result, status=status)
        return result
