"""报表工具模块。"""

from .html_reporter import (
    set_test_context,
    get_test_context,
    write_json_artifact,
    write_html_snapshot,
    build_summary_html,
    build_table_html,
    build_fields_html,
    build_artifacts_html,
)

__all__ = [
    "set_test_context",
    "get_test_context",
    "write_json_artifact",
    "write_html_snapshot",
    "build_summary_html",
    "build_table_html",
    "build_fields_html",
    "build_artifacts_html",
]
