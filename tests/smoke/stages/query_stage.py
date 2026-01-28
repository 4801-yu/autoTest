from __future__ import annotations

from typing import Any, Dict, List

from utils.helpers import ActionFailedError, AssertionFailedError

from ..events.event_handlers import build_error_payload
from .base_stage import BaseStage


class QueryStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(name="query", description="Run query assertions")

    def _execute_impl(self) -> Dict[str, Any]:
        if not self.context.capabilities.get("query"):
            raise ActionFailedError(
                "页面不支持查询",
                code="CAPABILITY_MISSING",
                context={"capabilities": self.context.capabilities},
                url=self.context.base_test.page.url,
            )

        base_test = self.context.base_test
        fields_meta = base_test.query_panel.get_query_titles()
        field_labels = [item.get("label", "") for item in fields_meta if item.get("label")]
        self._emit_fields_extracted("query", fields_meta)
        self._emit_action_executing("QUERY", summary="Start query field consistency check", fields=field_labels[:10])

        try:
            records = base_test.query_panel.fill_and_assert(fields_meta, table=base_test.table_utils)
        except Exception as exc:  # noqa: BLE001 - 统一事件上报
            error_payload = build_error_payload(exc, default_code="QUERY_FAILED")
            self._emit_action_failed("QUERY", error_payload)
            raise

        passed_count = sum(1 for record in records if record.get("passed"))
        failed_fields = [record.get("field", "") for record in records if not record.get("passed")]
        failed_fields = [field for field in failed_fields if field]
        total_checked = len(records)
        failed_count = max(0, total_checked - passed_count)

        rows: List[Dict[str, Any]] = []
        try:
            rows = base_test.table_utils.get_rows(limit=20, prefer="api")
        except Exception:
            rows = []
        sample_row = rows[0] if rows else {}

        result = {
            "summary": f"Query checked {total_checked} fields",
            "total_checked": total_checked,
            "passed_count": passed_count,
            "failed_count": failed_count,
            "failed_fields": failed_fields,
            "records": records,
            "rows": rows,
            "sample_row": sample_row,
        }

        status = "PASSED" if failed_count == 0 else "FAILED"
        self._emit_action_completed("QUERY", result, status=status)

        self.context.set_generated_data({"query_records": records})

        if failed_count > 0:
            raise AssertionFailedError(
                "查询一致性校验失败",
                code="QUERY_ASSERT_FAILED",
                context={"failed_fields": failed_fields[:10], "failed_count": failed_count},
                url=base_test.page.url,
            )

        return result


__all__ = ["QueryStage"]
