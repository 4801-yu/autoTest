from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List
import html
import json
from pathlib import Path

from utils.paths import decode_u_escapes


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


def _artifact_caption(artifact: Dict[str, Any]) -> str:
    path = str(artifact.get("path", "") or "")
    base = Path(path).name if path else ""
    friendly_base = decode_u_escapes(base)
    label = artifact.get("label") or friendly_base
    return decode_u_escapes(str(label or friendly_base or "artifact"))


def _artifact_grid(artifacts: List[Dict[str, Any]]) -> str:
    if not artifacts:
        return "<div class='smoke-empty'>No artifacts</div>"

    cards: List[str] = []
    for artifact in artifacts:
        path = str(artifact.get("path", "") or "")
        kind = str(artifact.get("kind", "artifact") or "artifact")
        base = Path(path).name if path else ""
        friendly_name = decode_u_escapes(base)
        caption = _artifact_caption(artifact)

        link = html.escape(path)
        title = html.escape(f"{caption} ({friendly_name})".strip())
        caption_html = html.escape(caption)
        file_html = html.escape(friendly_name)
        kind_html = html.escape(kind)

        if kind in {"screenshot", "failure_screenshot"} and path.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            body = (
                f"<a href='{link}' target='_blank' title='{title}'>"
                f"<img src='{link}' alt='{title}' class='smoke-artifact-thumb' />"
                "</a>"
            )
        else:
            body = f"<a href='{link}' target='_blank'>{file_html or html.escape(path)}</a>" if path else ""

        cards.append(
            "<div class='smoke-artifact-card'>"
            f"<div class='smoke-artifact-body'>{body}</div>"
            f"<div class='smoke-artifact-caption'>{caption_html}</div>"
            f"<div class='smoke-artifact-meta'>{kind_html} · {file_html}</div>"
            "</div>"
        )

    return "<div class='smoke-artifact-grid'>" + "".join(cards) + "</div>"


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
        mutation_summary = []
        for record in ctx.mutation_records or []:
            mutation_summary.append(
                {
                    "action": record.get("action"),
                    "strategy": record.get("strategy"),
                    "elapsed_ms": record.get("elapsed_ms"),
                    "unique_hint": record.get("unique_hint"),
                    "key_responses": record.get("key_responses"),
                }
            )

        artifacts_section = _artifact_grid(ctx.artifacts)

        sections = [
            _details("Metadata", _fmt(metadata), open_by_default=True),
            _details("Capabilities", _fmt(ctx.capabilities)),
            _details("Generated Data", _fmt(ctx.generated_data)),
            _details("Fields", _fmt(ctx.fields)),
            _details("Stage Records", _fmt(ctx.stage_records)),
            _details("Stage Table", _stage_table(ctx.stage_records), raw_html=True),
            _details("Wait Summary (Top3 by Stage)", _fmt(ctx.summarize_waits())),
            _details("Wait Records", _fmt(ctx.wait_records)),
            _details("Mutation Summary", _fmt(mutation_summary)),
            _details("Mutation Records", _fmt(ctx.mutation_records)),
            _details("Unique Hints", _fmt(ctx.unique_hints)),
            _details("Steps", _fmt(ctx.steps)),
            _details("Artifacts", artifacts_section, raw_html=True, open_by_default=True),
            _details("Artifacts (JSON)", _fmt(ctx.artifacts)),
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
