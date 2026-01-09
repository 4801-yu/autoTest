from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from utils.logger import get_logger
from utils.paths import sanitize_filename

logger = get_logger("HtmlReporter")


CONTEXT_ATTR = "_html_report_context"


def set_test_context(item: Any, work_id: str, payload: Dict[str, Any]) -> None:
    try:
        setattr(item, CONTEXT_ATTR, {"work_id": work_id, "payload": payload})
    except Exception as exc:
        logger.warning(f"设置测试上下文失败: {exc}")


def get_test_context(item: Any) -> Dict[str, Any]:
    return getattr(item, CONTEXT_ATTR, {})


def _safe_write(path: Path, data: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")
    except Exception as exc:
        logger.warning(f"写入失败: {path}, err={exc}")


def write_json_artifact(base_dir: Path, work_id: str, nodeid: str, payload: Dict[str, Any]) -> Optional[Path]:
    try:
        safe_work = sanitize_filename(work_id or "unknown")
        safe_node = sanitize_filename(nodeid)
        out_path = base_dir / "json" / safe_work / f"{safe_node}.json"
        _safe_write(out_path, json.dumps(payload, ensure_ascii=False, indent=2))
        return out_path
    except Exception as exc:
        logger.warning(f"写入 JSON 失败: {exc}")
        return None


def write_html_snapshot(base_dir: Path, work_id: str, nodeid: str, html: str) -> Optional[Path]:
    try:
        safe_work = sanitize_filename(work_id or "unknown")
        safe_node = sanitize_filename(nodeid)
        out_path = base_dir / "html_snapshots" / safe_work / f"{safe_node}.html"
        _safe_write(out_path, html)
        return out_path
    except Exception as exc:
        logger.warning(f"写入 HTML snapshot 失败: {exc}")
        return None


def build_summary_html(summary: Dict[str, Any]) -> str:
    executed = ", ".join(summary.get("executed") or []) or "未采集"
    assertions = "<br/>".join(summary.get("assertions") or []) or "未采集"
    soft_fails = "<br/>".join(summary.get("soft_fails") or []) or ""
    errors = "<br/>".join(summary.get("errors") or []) or ""
    soft_html = f"<div style='color:#b58900'><b>Soft Fails</b><br/>{soft_fails}</div>" if soft_fails else ""
    err_html = f"<div style='color:#dc322f'><b>Errors</b><br/>{errors}</div>" if errors else ""
    return (
        "<details open><summary><b>Summary</b></summary>"
        f"<div><b>Executed:</b> {executed}</div>"
        f"<div><b>Assertions:</b><br/>{assertions}</div>"
        f"{soft_html}{err_html}"
        "</details>"
    )


def build_table_html(title: str, rows: Dict[str, Any]) -> str:
    if not rows:
        body = "<tr><td colspan='2'>未采集</td></tr>"
    else:
        body = "".join(
            f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in rows.items()
        )
    return (
        f"<details><summary><b>{title}</b></summary>"
        "<table border='1' cellpadding='4' cellspacing='0'>"
        "<tr><th>Label</th><th>Value</th></tr>"
        f"{body}</table></details>"
    )


def build_fields_html(fields: Dict[str, Any]) -> str:
    def _rows(items: list[dict[str, Any]]) -> str:
        if not items:
            return "<tr><td colspan='3'>未采集</td></tr>"
        return "".join(
            "<tr>"
            f"<td>{i.get('label','')}</td>"
            f"<td>{i.get('type','')}</td>"
            f"<td>{i.get('required','')}</td>"
            "</tr>"
            for i in items
        )

    form_fields = fields.get("form_fields") or []
    query_fields = fields.get("query_fields") or []
    table_columns = fields.get("table_columns") or []

    table_rows = "".join(f"<tr><td>{c}</td></tr>" for c in table_columns) \
        if table_columns else "<tr><td>未采集</td></tr>"

    return (
        "<details><summary><b>Page Fields</b></summary>"
        "<div><b>Form Fields</b></div>"
        "<table border='1' cellpadding='4' cellspacing='0'>"
        "<tr><th>Label</th><th>Type</th><th>Required</th></tr>"
        f"{_rows(form_fields)}</table>"
        "<div style='margin-top:8px'><b>Query Fields</b></div>"
        "<table border='1' cellpadding='4' cellspacing='0'>"
        "<tr><th>Label</th><th>Type</th><th>Required</th></tr>"
        f"{_rows(query_fields)}</table>"
        "<div style='margin-top:8px'><b>Table Columns</b></div>"
        "<table border='1' cellpadding='4' cellspacing='0'>"
        "<tr><th>Column</th></tr>"
        f"{table_rows}</table>"
        "</details>"
    )


def build_artifacts_html(artifacts: Dict[str, Any]) -> str:
    links = []
    json_path = artifacts.get("json")
    if json_path:
        links.append(f"<div><b>JSON:</b> <a href='file://{json_path}'>{json_path}</a></div>")
    html_path = artifacts.get("html")
    if html_path:
        links.append(f"<div><b>HTML Snapshot:</b> <a href='file://{html_path}'>{html_path}</a></div>")
    if not links:
        links.append("<div>未采集</div>")
    return "<details><summary><b>Artifacts</b></summary>" + "".join(links) + "</details>"
