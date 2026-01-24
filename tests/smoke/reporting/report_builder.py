from __future__ import annotations

import html
import json
from typing import Any, Dict, Iterable, List


def _pretty(data: Any) -> str:
    try:
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception:
        return str(data)


def _details(title: str, body: Any, *, open_by_default: bool = False) -> str:
    content = _pretty(body)
    open_attr = " open" if open_by_default else ""
    return (
        f"<details{open_attr} class='smoke-details'>"
        f"<summary>{html.escape(title)}</summary>"
        f"<pre>{html.escape(content)}</pre>"
        "</details>"
    )


def _stage_table(stage_records: Iterable[Dict[str, Any]]) -> str:
    rows: List[str] = []
    for record in stage_records:
        stage = html.escape(str(record.get("stage_name", "")))
        status = html.escape(str(record.get("status", "")))
        duration = html.escape(str(record.get("duration_ms", "")))
        summary = html.escape(str(record.get("summary", "")))
        rows.append(
            "<tr>"
            f"<td>{stage}</td><td>{status}</td><td>{duration}</td><td>{summary}</td>"
            "</tr>"
        )
    if not rows:
        rows.append("<tr><td colspan='4'><em>No stage records</em></td></tr>")

    return (
        "<details open class='smoke-details'>"
        "<summary>Stages</summary>"
        "<table class='smoke-stage-table'>"
        "<thead><tr><th>Stage</th><th>Status</th><th>Duration(ms)</th><th>Summary</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
        "</details>"
    )


def _artifact_block(artifacts: Iterable[Dict[str, Any]]) -> str:
    items: List[str] = []
    for artifact in artifacts:
        path = html.escape(str(artifact.get("path", "")))
        label = html.escape(str(artifact.get("label", artifact.get("kind", "artifact"))))
        kind = html.escape(str(artifact.get("kind", "")))
        items.append(f"<li><strong>{label}</strong> [{kind}] — {path}</li>")
    if not items:
        items.append("<li><em>No artifacts</em></li>")
    return (
        "<details class='smoke-details'>"
        "<summary>Artifacts</summary>"
        f"<ul>{''.join(items)}</ul>"
        "</details>"
    )


class ReportBuilder:
    """Render ReportContext into a custom HTML details block."""

    def build_details(self, ctx) -> str:
        metadata = {
            "display_name": ctx.display_name,
            "menu_path": ctx.menu_path,
            "query_path": ctx.query_path,
            "action": ctx.action,
            "action_status": ctx.action_status,
            "final_status": ctx.final_status,
            "page_url": ctx.page_url,
            "started_at": ctx.started_at,
            "ended_at": ctx.ended_at,
        }

        parts = [
            "<div class='smoke-report'>",
            _details("Metadata", metadata, open_by_default=True),
            _stage_table(ctx.stage_records),
            _details("Capabilities", ctx.capabilities),
            _details("Generated Data", ctx.generated_data),
            _details("Fields", ctx.fields),
            _details("Stage Data", ctx.stage_data),
            _details("Steps", ctx.steps),
            _details("Warnings", ctx.warnings),
            _details("Errors", ctx.errors),
            _artifact_block(ctx.artifact_records),
            "</div>",
        ]
        return "".join(parts)
