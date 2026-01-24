from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List
import html
import json
from pathlib import Path


def _fmt(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _details(title: str, body: str, *, open_by_default: bool = False, raw_html: bool = False) -> str:
    open_attr = " open" if open_by_default else ""
    if raw_html:
        content = f"<div class='smoke-raw'>{body}</div>"
    else:
        content = f"<pre>{html.escape(body)}</pre>"
    return (
        f"<details{open_attr} class='smoke-details'>"
        f"<summary>{html.escape(title)}</summary>"
        f"{content}"
        "</details>"
    )


def _stage_table(stage_records: Iterable[Dict[str, Any]]) -> str:
    rows = []
    for record in stage_records or []:
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(record.get('stage_name', '')))}</td>"
            f"<td>{html.escape(str(record.get('status', '')))}</td>"
            f"<td>{html.escape(str(record.get('summary', '')))}</td>"
            f"<td>{html.escape(str(record.get('duration_ms', '')))}</td>"
            "</tr>"
        )
    if not rows:
        return "<div class='smoke-empty'>No stage records</div>"
    return (
        "<table class='smoke-stage-table'>"
        "<thead><tr><th>Stage</th><th>Status</th><th>Summary</th><th>Duration(ms)</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


@dataclass
class ReportBuilder:
    """将 ReportContext 渲染为 pytest-html 可嵌入的详情块。"""

    def render(self, ctx) -> str:  # ctx: ReportContext
        metadata = {
            "display_name": ctx.display_name,
            "menu_path": ctx.menu_path,
            "query_path": ctx.query_path,
            "action": ctx.action,
            "page_url": ctx.page_url,
            "final_status": ctx.final_status,
        }

        sections = [
            _details("Metadata", _fmt(metadata), open_by_default=True),
            _details("Capabilities", _fmt(ctx.capabilities)),
            _details("Generated Data", _fmt(ctx.generated_data)),
            _details("Fields", _fmt(ctx.fields)),
            _details("Stage Records", _fmt(ctx.stage_records)),
            _details("Stage Table", _stage_table(ctx.stage_records), raw_html=True),
            _details("Steps", _fmt(ctx.steps)),
            _details("Artifacts", _fmt(ctx.artifacts)),
        ]

        if ctx.warnings:
            sections.append(_details("Warnings", _fmt(ctx.warnings)))
        if ctx.errors:
            sections.append(_details("Errors", _fmt(ctx.errors), open_by_default=True))

        html_block = "<div class='smoke-report'>" + "".join(sections) + "</div>"
        self._write_details_file(ctx, html_block)
        return html_block

    def _write_details_file(self, ctx, html_block: str) -> Path | None:
        try:
            ctx.ensure_artifacts_dir()
            path = ctx.artifacts_dir / "details.html"
            path.write_text(html_block, encoding="utf-8")
            return path
        except Exception:
            return None


__all__ = ["ReportBuilder"]
