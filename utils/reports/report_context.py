"""
模块职责:
    ReportContext 测试过程总线，统一记录步骤、字段、表格、弹窗、通知与错误。

典型使用方式:
    report.add_step("login", {"user": "demo"})

常见失败原因与排查:
    - 未注入 report 导致诊断信息缺失
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import base64
import html
import json
import mimetypes

from config.settings import settings
from utils.helpers import UIAutomationError, decode_escaped_unicode, write_json
from utils.paths import sanitize_filename


REASON_CODES = {
    "NONE",
    "CAPABILITY_MISSING",
    "PERMISSION_MISMATCH",
    "WAIT_TIMEOUT",
    "NAVIGATE_FAIL",
    "DIALOG_NOT_APPEAR",
    "ELEMENT_NOT_FOUND",
    "COLUMN_MISALIGN",
    "TABLE_ASSERT_FAIL",
    "FIELD_MAPPING_FAIL",
    "QUERY_CONSISTENCY_FAILED",
    "BACKEND_ERROR_TOAST",
    "NETWORK_ERROR",
    "UNEXPECTED_EXCEPTION",
}

ACTION_ORDER = [
    "NAVIGATE",
    "QUERY",
    "CREATE",
    "UPDATE",
    "DELETE",
    "IMPORT",
    "EXPORT",
    "VERIFY",
    "CLEANUP",
]

STAGE_ORDER = [
    "SETUP",
    "NAVIGATE",
    "PROBE",
    "QUERY_META",
    "QUERY_ASSERT",
    "CREATE",
    "UPDATE",
    "DELETE",
    "IMPORT",
    "EXPORT",
    "VERIFY",
    "CLEANUP",
    "TEARDOWN",
    "DONE",
]


def _iso_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _format_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _safe_int(value: Optional[int]) -> str:
    return "" if value is None else str(value)


def _truncate_text(text: str, limit: int = 120) -> str:
    if len(text) <= limit:
        return text
    keep = max(10, limit // 2)
    return f"{text[:keep]}...{text[-keep:]}"


def _truncate_menu_path(items: List[str], limit: int = 6) -> str:
    if not items:
        return ""
    if len(items) <= limit:
        return " > ".join(items)
    return " > ".join(items[:2] + ["..."] + items[-2:])


def _normalize_reason_code(code: str) -> str:
    if code in REASON_CODES:
        return code
    normalized = code.upper()
    if "CAPABILITY" in normalized:
        return "CAPABILITY_MISSING"
    if "PERMISSION" in normalized:
        return "PERMISSION_MISMATCH"
    if "WAIT_TIMEOUT" in normalized:
        return "WAIT_TIMEOUT"
    if "DIALOG" in normalized:
        return "DIALOG_NOT_APPEAR"
    if "ELEMENT_NOT_FOUND" in normalized or "FIELD_NOT_FOUND" in normalized:
        return "ELEMENT_NOT_FOUND"
    if "TABLE_ASSERT" in normalized:
        return "TABLE_ASSERT_FAIL"
    if "TABLE_COLUMN" in normalized or "COLUMN_MISMATCH" in normalized:
        return "COLUMN_MISALIGN"
    if "QUERY" in normalized:
        return "QUERY_CONSISTENCY_FAILED"
    if "NAVIGATE" in normalized:
        return "NAVIGATE_FAIL"
    if "BACKEND" in normalized or "TOAST" in normalized:
        return "BACKEND_ERROR_TOAST"
    if "NETWORK" in normalized:
        return "NETWORK_ERROR"
    return "UNEXPECTED_EXCEPTION"


def _infer_stage(name: str) -> str:
    lowered = name.lower()
    if lowered.startswith("navigate"):
        return "NAVIGATE"
    if lowered.startswith("probe"):
        return "PROBE"
    if lowered.startswith("query.meta"):
        return "QUERY_META"
    if lowered.startswith("query.assert"):
        return "QUERY_ASSERT"
    if lowered.startswith("query"):
        return "QUERY_ASSERT"
    if lowered.startswith("wait"):
        return "VERIFY"
    if lowered.startswith("crud.create") or "create" in lowered:
        return "CREATE"
    if lowered.startswith("crud.update") or "update" in lowered:
        return "UPDATE"
    if lowered.startswith("crud.delete") or "delete" in lowered:
        return "DELETE"
    if lowered.startswith("import") or "import" in lowered:
        return "IMPORT"
    if lowered.startswith("export") or "export" in lowered:
        return "EXPORT"
    if lowered.startswith("cleanup"):
        return "CLEANUP"
    return "VERIFY"


def _guess_artifact_kind(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg"}:
        return "screenshot"
    if suffix in {".html", ".htm"}:
        return "html"
    if suffix == ".json":
        return "json"
    if suffix == ".log":
        return "log"
    if suffix == ".zip":
        return "trace"
    if suffix in {".webm", ".mp4"}:
        return "video"
    return "file"


@dataclass
class ReportContext:
    run_id: str
    work_id: str
    test_id: str
    nodeid: str
    display_name: str = ""
    test_title: str = ""
    menu_path: List[str] = field(default_factory=list)
    query_path: str = ""
    url: str = ""
    module: str = ""
    tenant: str = ""
    actions_declared: List[str] = field(default_factory=list)
    actions_executed: List[str] = field(default_factory=list)
    actions_skipped: List[Dict[str, Any]] = field(default_factory=list)
    current_action: str = ""
    capabilities: Dict[str, bool] = field(default_factory=dict)
    generated_data: Dict[str, Any] = field(default_factory=dict)
    fields: Dict[str, List[str]] = field(default_factory=lambda: {"form": [], "table": [], "query": []})
    mapping: Optional[Dict[str, Any]] = None
    steps: List[Dict[str, Any]] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    dialogs: List[Dict[str, Any]] = field(default_factory=list)
    notifications: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    soft_fails: List[Dict[str, Any]] = field(default_factory=list)
    stage_records: List[Dict[str, Any]] = field(default_factory=list)
    artifacts_dir: Path = field(default_factory=Path)
    artifacts: List[Dict[str, Any]] = field(default_factory=list)
    started_at: str = field(default_factory=_iso_now)
    ended_at: str = ""
    result_status: str = "PASSED"
    result_stage: str = "VERIFY"
    result_reason_code: str = "NONE"
    result_message: str = ""
    result_checks: Optional[Dict[str, Any]] = None
    result_repro: Optional[Dict[str, Any]] = None
    _started_at_dt: datetime = field(default_factory=datetime.now, repr=False)

    def ensure_artifacts_dir(self) -> None:
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    def set_paths(self, menu_path: Union[str, List[str]], query_path: Optional[str] = None) -> None:
        if isinstance(menu_path, list):
            self.menu_path = [item for item in menu_path if item]
        else:
            parts = [part.strip() for part in (menu_path or "").split(">") if part.strip()]
            self.menu_path = parts
        if query_path is not None:
            self.query_path = query_path

    def set_display_name(self, display_name: str) -> None:
        self.display_name = display_name or ""
        self.test_title = self.display_name

    def set_actions(self, actions: List[str]) -> None:
        normalized = [action.upper() for action in actions if action]
        self.actions_declared = list(dict.fromkeys(normalized))
        if len(self.actions_declared) == 1:
            self.current_action = self.actions_declared[0]

    def set_action(self, action: str) -> None:
        if not action:
            return
        normalized = action.upper()
        self.current_action = normalized
        self.actions_declared = [normalized]

    def add_action(self, action: str) -> None:
        if action:
            normalized = action.upper()
            if normalized not in self.actions_declared:
                self.actions_declared.append(normalized)

    def add_executed_action(self, action: str) -> None:
        if action:
            normalized = action.upper()
            if normalized not in self.actions_executed:
                self.actions_executed.append(normalized)

    def add_skipped_action(self, action: str, reason: str = "", message: str = "") -> None:
        if not action:
            return
        payload = {"action": action.upper(), "reason_code": reason or "SKIPPED", "message": message}
        self.actions_skipped.append(payload)

    def set_capabilities(self, capabilities: Dict[str, bool]) -> None:
        self.capabilities = dict(capabilities)

    def add_data(self, data: Dict[str, Any]) -> None:
        if not data:
            return
        self.generated_data.update(data)

    def add_fields(self, category: str, values: List[str]) -> None:
        if not values:
            return
        if category not in self.fields:
            self.fields[category] = []
        existing = set(self.fields[category])
        for value in values:
            if value and value not in existing:
                self.fields[category].append(value)
                existing.add(value)

    def add_soft_fail(self, message: str) -> None:
        if not message:
            return
        stage = self._last_stage()
        self.soft_fails.append(
            self._error_item(
                message=message,
                code="UNEXPECTED_EXCEPTION",
                stage=stage,
                step=self._last_step_name(),
            )
        )

    def add_error(self, error: Union[str, Exception, UIAutomationError]) -> None:
        """
        记录错误信息（统一异常出口）。

        Args:
            error: UIAutomationError、Exception 或字符串。

        说明:
            - UIAutomationError 会保留 code/context/url 等诊断字段。
            - 普通异常则记录 message 字符串。
        """
        if not error:
            return
        if isinstance(error, UIAutomationError):
            code = _normalize_reason_code(error.code)
            context = dict(error.context or {})
            if error.url:
                context.setdefault("url", error.url)
            if error.screenshot_path:
                self.add_artifact(Path(error.screenshot_path), name="on_error")
            item = self._error_item(
                message=error.message,
                code=code,
                stage=self._last_stage(),
                step=self._last_step_name(),
                context=context,
                url=error.url,
                screenshot_path=error.screenshot_path,
            )
            self.errors.append(item)
            return
        message = str(error)
        self.errors.append(
            self._error_item(
                message=message,
                code="UNEXPECTED_EXCEPTION",
                stage=self._last_stage(),
                step=self._last_step_name(),
            )
        )

    def add_step(
        self,
        name: str,
        data: Optional[Dict[str, Any]] = None,
        *,
        stage: Optional[str] = None,
        title: Optional[str] = None,
        target: Optional[str] = None,
        outcome: Optional[str] = None,
        duration_ms: Optional[int] = None,
        error: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        记录步骤信息。

        Args:
            name: 步骤名称。
            data: 诊断数据（键值对）。
        """
        payload = data or {}
        stage_value = stage or _infer_stage(name)
        resolved_outcome = outcome or self._infer_outcome(name, payload, error)
        step = {
            "ts": _iso_now(),
            "stage": stage_value,
            "name": name,
            "title": title or name,
            "target": target,
            "data": self._limit_step_data(payload, name),
            "outcome": resolved_outcome,
            "duration_ms": duration_ms,
            "error": error,
        }
        self.steps.append({k: v for k, v in step.items() if v not in (None, "", [])})

    def add_field_action(
        self, action: str, label: str, value: Any, control_type: str, result: str
    ) -> None:
        """
        记录表单字段动作。

        Args:
            action: 动作名（fill/get/clear）。
            label: 字段标签。
            value: 目标或实际值。
            control_type: 控件类型。
            result: 结果标记（success/fail）。
        """
        self.add_step(
            f"form.{action}.field",
            {
                "field_name": label,
                "value": value,
                "control_type": control_type,
                "result": result,
            },
            stage="CREATE",
            title=f"{action} field",
        )

    def add_table_snapshot(self, columns: List[str], rows_preview: List[Dict[str, Any]]) -> None:
        """
        记录表格快照。

        Args:
            columns: 列名列表。
            rows_preview: 预览行数据（通常取前 3 行）。
        """
        preview = rows_preview[:3]
        self.tables.append(
            {
                "ts": _iso_now(),
                "stage": "QUERY",
                "table_id": "main",
                "columns": columns,
                "rows_preview": preview,
            }
        )

    def add_dialog_action(self, title: str, action: str, detail: Dict[str, Any]) -> None:
        """
        记录弹窗操作。

        Args:
            title: 弹窗标题。
            action: 动作名。
            detail: 详细信息。
        """
        fields = []
        label = detail.get("label") if isinstance(detail, dict) else None
        if label:
            fields.append(label)
        self.dialogs.append({"title": title, "visible": True, "fields": fields, "ts": _iso_now()})
        self.add_step(
            f"dialog.{action}",
            {"title": title, **(detail or {})},
            stage="VERIFY",
            title=f"dialog {action}",
        )

    def add_notification(self, title: str, message: str, level: str) -> None:
        """
        记录通知信息。

        Args:
            title: 通知标题。
            message: 通知内容。
            level: 通知级别（info/warn/error）。
        """
        payload = f"{title} {message}".strip()
        level_map = {"warn": "warning"}
        notif_type = level_map.get(level, level) or "info"
        self.notifications.append(
            {"type": notif_type, "message": payload, "ts": _iso_now()}
        )

    def add_artifact(
        self,
        path: Path,
        *,
        kind: Optional[str] = None,
        name: Optional[str] = None,
        stage: Optional[str] = None,
        mime: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        try:
            relative = path.relative_to(settings.RESULTS_DIR)
            relative_path = relative.as_posix()
        except ValueError:
            relative_path = str(path)
        if mime is None:
            guessed, _ = mimetypes.guess_type(str(path))
            mime = guessed
        payload = {
            "kind": kind or _guess_artifact_kind(path),
            "name": name or path.stem,
            "path": relative_path,
            "ts": _iso_now(),
            "stage": stage or self._last_stage(),
            "mime": mime,
            "meta": meta or {},
        }
        self.artifacts.append(payload)

    def set_result(
        self,
        *,
        status: str,
        stage: Optional[str] = None,
        reason_code: Optional[str] = None,
        message: Optional[str] = None,
        checks: Optional[Dict[str, Any]] = None,
        repro: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.result_status = status
        if stage:
            self.result_stage = stage
        if reason_code:
            self.result_reason_code = _normalize_reason_code(reason_code)
        if message is not None:
            self.result_message = message
        if checks is not None:
            self.result_checks = self._normalize_checks(checks)
        if repro is not None:
            self.result_repro = dict(repro)

    def set_checks(self, checks: Dict[str, Any]) -> None:
        self.result_checks = self._normalize_checks(checks)

    def set_repro(self, repro: Dict[str, Any]) -> None:
        self.result_repro = dict(repro)

    def add_stage_record(self, record: Dict[str, Any]) -> None:
        if not record:
            return
        stage = record.get("stage") or "DONE"
        payload = {
            "stage": stage,
            "status": record.get("status", "SKIPPED"),
            "summary": record.get("summary", ""),
            "evidence": record.get(
                "evidence", {"screenshots": [], "table_snapshots": 0, "notifications": 0}
            ),
            "data": record.get("data"),
            "error": record.get("error"),
        }
        self.stage_records.append({k: v for k, v in payload.items() if v not in (None, "")})

    def finalize(self) -> None:
        if not self.ended_at:
            self.ended_at = _iso_now()
        if not self.result_message:
            self.result_message = "Test completed"
        if not self.result_stage:
            self.result_stage = self._last_stage()
        if not self.result_reason_code:
            self.result_reason_code = "NONE"
        if self.generated_data:
            self._write_extra_artifact("generated_data.json", self.generated_data, "generated_data")
        if self.capabilities:
            self._write_extra_artifact("capabilities.json", self.capabilities, "capabilities")
        self._ensure_stage_records()

    def apply_pytest_report(self, report) -> None:
        if report is None:
            return
        if report.failed:
            status = "FAILED"
            reason = self._last_error_code() or "UNEXPECTED_EXCEPTION"
            message = self._last_error_message() or "Test failed"
        elif report.skipped:
            status = "SKIPPED"
            reason = "NONE"
            message = "Test skipped"
        else:
            status = "PASSED"
            reason = "NONE"
            message = "Test passed"
        self.set_result(
            status=status,
            stage=self._last_stage(),
            reason_code=reason,
            message=message,
        )

    def to_dict(self) -> Dict[str, Any]:
        duration_ms = self._duration_ms()
        result = {
            "status": self.result_status,
            "stage": self.result_stage,
            "reason_code": self.result_reason_code,
            "message": self.result_message,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "duration_ms": duration_ms,
            "metrics": self._build_metrics(),
        }
        if self.result_checks:
            result["checks"] = self.result_checks
        if self.result_repro:
            result["repro"] = self.result_repro
        return {
            "schema_version": "1.0",
            "run_id": self.run_id,
            "work_id": self.work_id,
            "test_id": self.test_id,
            "nodeid": self.nodeid,
            "display_name": self.display_name,
            "page": {
                "menu_path": self.menu_path,
                "query_path": self.query_path or "",
                "url": self.url or "",
                "module": self.module or None,
                "tenant": self.tenant or None,
            },
            "env": self._env_meta(),
            "actions": {
                "declared": self.actions_declared,
                "executed": self.actions_executed,
                "skipped": self._normalized_skipped_actions(),
            },
            "result": result,
            "stage_records": self._ensure_stage_records(),
            "steps": self.steps,
            "errors": self._normalized_errors(self.errors),
            "soft_fails": self._normalized_errors(self.soft_fails),
            "fields": {
                "form": self.fields.get("form", []),
                "query": self.fields.get("query", []),
                "table": self.fields.get("table", []),
                "mapping": self.mapping,
            },
            "tables": self.tables,
            "dialogs": self.dialogs,
            "notifications": self.notifications,
            "artifacts": self._normalized_artifacts(),
        }

    def write_context(self) -> Path:
        self.ensure_artifacts_dir()
        path = self.artifacts_dir / "context.json"
        write_json(path, self.to_dict())
        self.add_artifact(path, name="context")
        return path

    def summarize_data(self) -> str:
        if not self.generated_data:
            return ""
        keys = list(self.generated_data.keys())[:3]
        return ", ".join(keys)

    def summarize_fields(self) -> str:
        return ", ".join(
            [
                f"form={len(self.fields.get('form', []))}",
                f"table={len(self.fields.get('table', []))}",
                f"query={len(self.fields.get('query', []))}",
            ]
        )

    def summary_artifacts(self) -> str:
        return ", ".join([artifact.get("path", "") for artifact in self._normalized_artifacts()])

    def to_user_properties(self) -> List[tuple[str, str]]:
        action_value = self.current_action or (self.actions_declared[0] if self.actions_declared else "")
        return [
            ("PATH", " > ".join(self.menu_path)),
            ("QUERY", self.query_path),
            ("ACTION", action_value),
        ]

    def _details_block(self, title: str, body: str, open_by_default: bool = False) -> str:
        open_attr = " open" if open_by_default else ""
        return f"<details{open_attr}><summary>{html.escape(title)}</summary>{body}</details>"

    def to_html_details(self) -> str:
        failed = self.result_status == "FAILED"
        parts = [
            self._details_block("Overview", self._render_overview(), open_by_default=True),
            self._details_block("Result Summary", self._render_result_summary(), open_by_default=True),
            self._details_block(
                "Evidence",
                self._render_evidence(),
                open_by_default=True,
            ),
            self._details_block(
                "Fields & Mapping",
                self._render_fields_mapping(),
                open_by_default=failed,
            ),
            self._details_block(
                "Steps Timeline",
                self._render_stage_records(),
                open_by_default=failed,
            ),
            self._details_block(
                "Raw Attachments",
                self._render_raw_attachments(),
                open_by_default=False,
            ),
        ]
        return "".join(parts)

    def _env_meta(self) -> Dict[str, Any]:
        return {
            "base_url": settings.front_end_url,
            "browser": settings.BROWSER_CONFIG.get("browser_type", ""),
            "headless": settings.BROWSER_CONFIG.get("headless", False),
            "viewport": settings.BROWSER_CONFIG.get("viewport", {"width": 0, "height": 0}),
            "locale": settings.BROWSER_CONFIG.get("locale"),
            "timezone": settings.BROWSER_CONFIG.get("timezone"),
            "username": settings.LOGIN_CONFIG.get("username", ""),
        }

    def _render_kv_table(self, rows: List[tuple[str, str]]) -> str:
        body = []
        body.append("<table>")
        for key, value in rows:
            body.append(
                f"<tr><th style='text-align:left;padding:4px'>{html.escape(key)}</th>"
                f"<td style='padding:4px'>{value}</td></tr>"
            )
        body.append("</table>")
        return "".join(body)

    def _render_badge(self, status: str) -> str:
        colors = {
            "PASSED": "#2d8a34",
            "FAILED": "#c62828",
            "SKIPPED": "#6d6d6d",
            "SOFT_FAIL": "#ef6c00",
        }
        color = colors.get(status, "#1976d2")
        return f"<span style='color:white;background:{color};padding:2px 6px;border-radius:4px'>{html.escape(status)}</span>"

    def _render_overview(self) -> str:
        menu = _truncate_menu_path(self.menu_path)
        url = _truncate_text(self.url or "", limit=120)
        actions = (
            f"declared={','.join(self.actions_declared) or '-'}; "
            f"executed={','.join(self.actions_executed) or '-'}; "
            f"skipped={len(self.actions_skipped)}"
        )
        action_value = self.current_action or (self.actions_declared[0] if self.actions_declared else "-")
        metrics = self._build_metrics()
        env_meta = self._env_meta()
        fields_summary = metrics["fields"]
        rows = [
            ("Status", self._render_badge(self.result_status)),
            ("Stage", html.escape(self.result_stage)),
            ("Reason", html.escape(self.result_reason_code)),
            ("Message", html.escape(self.result_message)),
            ("Display", html.escape(decode_escaped_unicode(self.display_name)) or "-"),
            ("Menu Path", html.escape(decode_escaped_unicode(menu)) or "-"),
            ("Query Path", html.escape(self.query_path) if self.query_path else "-"),
            ("URL", html.escape(url) if url else "-"),
            ("Action", html.escape(action_value)),
            ("Actions", html.escape(actions)),
            (
                "Env",
                html.escape(
                    f"{env_meta['base_url']} | {env_meta['browser']} | headless={env_meta['headless']} | {env_meta['viewport']}"
                ),
            ),
            ("Duration (ms)", html.escape(str(self._duration_ms()))),
            (
                "Metrics",
                html.escape(
                    f"errors={metrics['errors']}, soft={metrics['soft_fails']}, "
                    f"artifacts={metrics['artifacts']}, "
                    f"fields=form:{fields_summary['form']},query:{fields_summary['query']},table:{fields_summary['table']}"
                ),
            ),
        ]
        return self._render_kv_table(rows)

    def _render_result_summary(self) -> str:
        matrix = self._render_action_matrix()
        last_step = self._last_step_name()
        summary_lines = [
            f"Stage: {html.escape(self.result_stage)}",
            f"Reason: {html.escape(self.result_reason_code)}",
            f"Message: {html.escape(self.result_message)}",
        ]
        if last_step:
            summary_lines.append(f"Last Step: {html.escape(last_step)}")
        summary_html = "<br/>".join(summary_lines)
        checks_html = self._render_checks_summary()
        repro_html = self._render_repro_summary()
        return f"{matrix}<div style='margin-top:6px'>{summary_html}</div>{checks_html}{repro_html}"

    def _render_action_matrix(self) -> str:
        rows = []
        declared = set(self.actions_declared)
        executed = set(self.actions_executed)
        skipped_actions = self._normalized_skipped_actions()
        skipped_map = {item.get("action"): item for item in skipped_actions if item.get("action")}
        action_list = [a for a in ACTION_ORDER if a in declared]
        if not action_list:
            return "<div>-</div>"
        rows.append("<table>")
        rows.append(
            "<tr><th>Action</th><th>Status</th><th>Duration</th><th>Note</th></tr>"
        )
        for action in action_list:
            if action in skipped_map:
                status = "SKIPPED"
                note = skipped_map[action].get("detail") or skipped_map[action].get("reason") or ""
            elif action in executed:
                status = "FAILED" if self.result_status == "FAILED" and self.result_stage == action else "PASSED"
                note = ""
            else:
                status = "SKIPPED"
                note = "declared"
            rows.append(
                f"<tr><td>{html.escape(action)}</td><td>{html.escape(status)}</td>"
                f"<td></td><td>{html.escape(note)}</td></tr>"
            )
        rows.append("</table>")
        return "".join(rows)

    def _render_checks_summary(self) -> str:
        checks = self.result_checks or {}
        query_check = checks.get("query_check")
        if not query_check:
            return ""
        failed_fields = query_check.get("failed_fields", [])
        failed_list = ", ".join(failed_fields[:10]) if failed_fields else "-"
        return (
            "<div style='margin-top:6px'>"
            f"Query Check: total={query_check.get('total', 0)}, "
            f"passed={query_check.get('passed', 0)}, failed={query_check.get('failed', 0)}"
            f"<br/>Failed Fields: {html.escape(failed_list)}"
            "</div>"
        )

    def _render_repro_summary(self) -> str:
        repro = self.result_repro
        if not repro:
            return ""
        rows = []
        for key, value in repro.items():
            rows.append((key, html.escape(str(value))))
        return f"<div style='margin-top:6px'>{self._render_kv_table(rows)}</div>"

    def _render_evidence(self) -> str:
        screenshots = [a for a in self._normalized_artifacts() if a.get("kind") == "screenshot"]
        screenshots.sort(key=lambda a: a.get("ts", ""))
        screenshot_html = []
        if screenshots:
            for artifact in screenshots[:6]:
                path = artifact.get("path", "")
                name = artifact.get("name", "")
                caption = html.escape(
                    decode_escaped_unicode(name or artifact.get("meta", {}).get("stage", "screenshot"))
                )
                image_src = self._artifact_image_src(artifact)
                screenshot_html.append(
                    f"<div style='margin:4px 0'><a href='{html.escape(path)}'>{caption}</a>"
                    f"<br/><img src='{html.escape(image_src)}' style='max-width:320px'/></div>"
                )
            if len(screenshots) > 6:
                extra = [a.get("path", "") for a in screenshots[6:]]
                screenshot_html.append(f"<div>More screenshots: {html.escape(', '.join(extra))}</div>")
        else:
            screenshot_html.append("<div>No screenshots</div>")

        error_lines = [
            f"[{err.get('stage')}] {err.get('code')}: {err.get('message')}"
            for err in self._normalized_errors(self.errors)[:5]
        ]
        step_lines = [
            f"[{step.get('outcome')}] {step.get('name')}"
            for step in self.steps[-15:]
        ]
        logs = self._collect_evidence_logs() + error_lines + step_lines
        log_html = "<pre style='max-height:200px;overflow:auto'>" + html.escape("\n".join(logs[:200])) + "</pre>"
        return "".join(screenshot_html) + log_html

    def _render_fields_mapping(self) -> str:
        limit = 80
        rows = []
        query_fields = self.fields.get("query", [])
        form_fields = self.fields.get("form", [])
        table_fields = self.fields.get("table", [])
        rows.append(
            f"<div>Query Fields ({len(query_fields)}): "
            f"{html.escape(', '.join(query_fields[:limit]) or '-')} "
            f"{'(truncated)' if len(query_fields) > limit else ''}</div>"
        )
        rows.append(
            f"<div>Form Fields ({len(form_fields)}): "
            f"{html.escape(', '.join(form_fields[:limit]) or '-')} "
            f"{'(truncated)' if len(form_fields) > limit else ''}</div>"
        )
        rows.append(
            f"<div>Table Columns ({len(table_fields)}): "
            f"{html.escape(', '.join(table_fields[:limit]) or '-')} "
            f"{'(truncated)' if len(table_fields) > limit else ''}</div>"
        )
        if self.mapping:
            rows.append("<div>Mapping Diagnostics:</div>")
            missing = self.mapping.get("missing_in_table", [])
            if missing:
                rows.append(
                    f"<div style='color:#c62828'>Missing in table: {html.escape(', '.join(missing))}</div>"
                )
            rows.append(f"<pre>{html.escape(_format_json(self._trim_mapping_candidates(self.mapping)))}</pre>")
        return "".join(rows)

    def _render_steps_timeline(self) -> str:
        grouped = {stage: [] for stage in STAGE_ORDER}
        for step in self.steps:
            stage = step.get("stage") or "VERIFY"
            grouped.setdefault(stage, []).append(step)
        parts = []
        for stage in STAGE_ORDER:
            steps = grouped.get(stage, [])
            if not steps:
                continue
            parts.append(f"<div><strong>{html.escape(stage)}</strong></div>")
            parts.append("<table>")
            parts.append("<tr><th>Time</th><th>Name</th><th>Title</th><th>Target</th><th>Outcome</th><th>Duration</th></tr>")
            for step in steps:
                parts.append(
                    "<tr>"
                    f"<td>{html.escape(step.get('ts', ''))}</td>"
                    f"<td>{html.escape(step.get('name', ''))}</td>"
                    f"<td>{html.escape(step.get('title', ''))}</td>"
                    f"<td>{html.escape(str(step.get('target', '')))}</td>"
                    f"<td>{html.escape(step.get('outcome', ''))}</td>"
                    f"<td>{html.escape(_safe_int(step.get('duration_ms')))}</td>"
                    "</tr>"
                )
                if step.get("outcome") == "FAIL" and step.get("error"):
                    error = step.get("error", {})
                    context = self._filter_error_context(error.get("context", {}))
                    parts.append(
                        "<tr><td colspan='6'>"
                        f"Error: {html.escape(error.get('code', ''))} "
                        f"{html.escape(error.get('message', ''))}<br/>"
                        f"Context: {html.escape(_format_json(context))}"
                        "</td></tr>"
                    )
            parts.append("</table>")
        return "".join(parts) if parts else "<div>-</div>"

    def _render_stage_records(self) -> str:
        if not self.stage_records:
            return "<div>-</div>"
        parts = []
        parts.append("<table>")
        parts.append(
            "<tr><th>Stage</th><th>Status</th><th>Summary</th><th>Evidence</th><th>Error</th></tr>"
        )
        for record in self.stage_records:
            evidence = record.get("evidence", {})
            error = record.get("error", {})
            parts.append(
                "<tr>"
                f"<td>{html.escape(record.get('stage', ''))}</td>"
                f"<td>{html.escape(record.get('status', ''))}</td>"
                f"<td>{html.escape(record.get('summary', ''))}</td>"
                f"<td>{html.escape(_format_json(evidence))}</td>"
                f"<td>{html.escape(_format_json(error)) if error else ''}</td>"
                "</tr>"
            )
        parts.append("</table>")
        return "".join(parts)

    def _render_raw_attachments(self) -> str:
        essentials = {"context.json", "smoke_result.json", "trace.zip", "video.webm"}
        items = []
        for artifact in self._normalized_artifacts():
            path = artifact.get("path", "")
            name = artifact.get("name", "")
            marker = " (required)" if Path(path).name in essentials else ""
            display = decode_escaped_unicode(name or path)
            items.append(
                "<li>"
                f"{html.escape(artifact.get('ts', ''))} "
                f"[{html.escape(artifact.get('kind', ''))}] "
                f"<a href='{html.escape(path)}'>{html.escape(display)}</a>{marker}</li>"
            )
        return "<ul>" + "".join(items) + "</ul>" if items else "<div>-</div>"

    def _trim_mapping_candidates(self, mapping: Dict[str, Any]) -> Dict[str, Any]:
        trimmed = dict(mapping)
        candidates = mapping.get("similar_candidates")
        if isinstance(candidates, dict):
            limited = {}
            for key, values in candidates.items():
                if isinstance(values, list):
                    limited[key] = values[:3]
            trimmed["similar_candidates"] = limited
        return trimmed

    def _filter_error_context(self, context: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(context, dict):
            return {}
        keys = {
            "url",
            "selector",
            "expected",
            "actual",
            "timeout_ms",
            "table_id",
            "column_key",
            "field_name",
            "dialog_title",
        }
        return {k: v for k, v in context.items() if k in keys}

    def _build_metrics(self) -> Dict[str, Any]:
        return {
            "errors": len(self._normalized_errors(self.errors)),
            "soft_fails": len(self._normalized_errors(self.soft_fails)),
            "artifacts": len(self._normalized_artifacts()),
            "fields": {
                "form": len(self.fields.get("form", [])),
                "query": len(self.fields.get("query", [])),
                "table": len(self.fields.get("table", [])),
            },
            "query_check": self._query_check_metrics(),
        }

    def _crud_metrics(self) -> Dict[str, Optional[str]]:
        metrics: Dict[str, Optional[str]] = {}
        for action in ("CREATE", "UPDATE", "DELETE", "QUERY", "IMPORT", "EXPORT"):
            if action not in self.actions_declared:
                continue
            if action in self.actions_executed:
                metrics[action] = "PASSED" if self.result_status == "PASSED" else self.result_status
            else:
                metrics[action] = "SKIPPED"
        return metrics

    def _query_check_metrics(self) -> Dict[str, int]:
        checks = self.result_checks or {}
        query_check = checks.get("query_check", {})
        return {
            "total": int(query_check.get("total", 0)),
            "passed": int(query_check.get("passed", 0)),
            "failed": int(query_check.get("failed", 0)),
        }

    def _duration_ms(self) -> int:
        if not self.ended_at:
            return 0
        try:
            end_dt = datetime.fromisoformat(self.ended_at)
        except ValueError:
            end_dt = datetime.now()
        return int((end_dt - self._started_at_dt).total_seconds() * 1000)

    def _error_item(
        self,
        *,
        message: str,
        code: str,
        stage: str,
        step: Optional[str],
        context: Optional[Dict[str, Any]] = None,
        url: Optional[str] = None,
        screenshot_path: Optional[str] = None,
        stack: Optional[str] = None,
    ) -> Dict[str, Any]:
        payload = {
            "code": _normalize_reason_code(code),
            "message": message,
            "stage": stage,
            "step": step,
            "context": context or {},
            "url": url,
            "screenshot_path": screenshot_path,
            "stack": stack,
            "ts": _iso_now(),
        }
        return {k: v for k, v in payload.items() if v not in (None, "", {})}

    def _last_stage(self) -> str:
        if self.steps:
            return self.steps[-1].get("stage", "VERIFY")
        return "VERIFY"

    def _last_step_name(self) -> str:
        if not self.steps:
            return ""
        return self.steps[-1].get("name", "")

    def _last_error_code(self) -> str:
        errors = self._normalized_errors(self.errors)
        if not errors:
            return ""
        return errors[-1].get("code", "")

    def _last_error_message(self) -> str:
        errors = self._normalized_errors(self.errors)
        if not errors:
            return ""
        return errors[-1].get("message", "")

    def _infer_outcome(
        self, name: str, data: Dict[str, Any], error: Optional[Dict[str, Any]]
    ) -> str:
        if error:
            return "FAIL"
        result = str(data.get("result", "")).lower()
        if result in {"pass", "passed", "success", "ok"}:
            return "PASS"
        if result in {"fail", "failed", "error"}:
            return "FAIL"
        if result in {"skip", "skipped"}:
            return "SKIP"
        if "error" in name.lower():
            return "FAIL"
        return "INFO"

    def _limit_step_data(self, data: Dict[str, Any], name: str) -> Dict[str, Any]:
        if not data:
            return {}
        serialized = json.dumps(data, ensure_ascii=False)
        if len(serialized.encode("utf-8")) <= 2048:
            return self._truncate_step_data(data)
        self.ensure_artifacts_dir()
        safe = sanitize_filename(name)[:40]
        path = self.artifacts_dir / f"step_data_{safe}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        write_json(path, data)
        self.add_artifact(path, name=f"{name}_data", kind="json")
        return {"artifact": path.relative_to(settings.RESULTS_DIR).as_posix(), "note": "payload truncated"}

    def _truncate_step_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        trimmed: Dict[str, Any] = {}
        for key, value in data.items():
            if isinstance(value, list):
                trimmed[key] = value[:20]
            elif isinstance(value, str):
                trimmed[key] = value[:500]
            else:
                trimmed[key] = value
        return trimmed

    def _collect_evidence_logs(self) -> List[str]:
        logs: List[str] = []
        for error in self._normalized_errors(self.errors)[-5:]:
            logs.append(f"[ERROR] {error.get('code')}: {error.get('message')}")
            context = error.get("context", {})
            if error.get("code") == "WAIT_TIMEOUT":
                target = context.get("selector") or context.get("target")
                url = context.get("url")
                timeout = context.get("timeout_ms")
                logs.append(f"  wait target={target} url={url} timeout_ms={timeout}")
        steps = self.steps
        last_fail_index = None
        for idx in range(len(steps) - 1, -1, -1):
            if steps[idx].get("outcome") == "FAIL":
                last_fail_index = idx
                break
        slice_steps = steps[last_fail_index:] if last_fail_index is not None else steps[-30:]
        for step in slice_steps[-30:]:
            logs.append(
                f"[{step.get('outcome')}] {step.get('name')} | {step.get('title')} | {step.get('target', '')}"
            )
        return logs[:200]

    def _normalized_errors(self, items: List[Any]) -> List[Dict[str, Any]]:
        normalized: List[Dict[str, Any]] = []
        for item in items:
            if isinstance(item, dict):
                message = item.get("message") or item.get("error") or str(item)
                code = _normalize_reason_code(item.get("code", "UNEXPECTED_EXCEPTION"))
                normalized.append(
                    {
                        "code": code,
                        "message": message,
                        "stage": item.get("stage") or self._last_stage(),
                        "step": item.get("step") or self._last_step_name(),
                        "context": item.get("context", {}),
                        "url": item.get("url"),
                        "screenshot_path": item.get("screenshot_path"),
                        "stack": item.get("stack"),
                        "ts": item.get("ts") or _iso_now(),
                    }
                )
                continue
            if isinstance(item, str):
                normalized.append(
                    self._error_item(
                        message=item,
                        code="UNEXPECTED_EXCEPTION",
                        stage=self._last_stage(),
                        step=self._last_step_name(),
                    )
                )
                continue
        return normalized

    def _normalized_artifacts(self) -> List[Dict[str, Any]]:
        normalized: List[Dict[str, Any]] = []
        for item in self.artifacts:
            if isinstance(item, dict):
                path = item.get("path", "")
                normalized.append(
                    {
                        "kind": item.get("kind") or _guess_artifact_kind(Path(path)),
                        "name": item.get("name") or Path(path).stem,
                        "path": Path(path).as_posix(),
                        "ts": item.get("ts") or _iso_now(),
                        "stage": item.get("stage") or "DONE",
                        "mime": item.get("mime"),
                        "meta": item.get("meta", {}),
                    }
                )
                continue
            if isinstance(item, str):
                path = Path(item)
                normalized.append(
                    {
                        "kind": _guess_artifact_kind(path),
                        "name": path.stem,
                        "path": path.as_posix(),
                        "ts": _iso_now(),
                        "stage": "DONE",
                        "mime": None,
                        "meta": {},
                    }
                )
        return normalized

    def _normalized_skipped_actions(self) -> List[Dict[str, Any]]:
        normalized: List[Dict[str, Any]] = []
        for item in self.actions_skipped:
            if isinstance(item, dict):
                action = item.get("action")
                normalized.append(
                    {
                        "action": action.upper() if isinstance(action, str) else action,
                        "reason": item.get("reason_code") or item.get("reason"),
                        "detail": item.get("message", ""),
                    }
                )
        return normalized

    def _artifact_image_src(self, artifact: Dict[str, Any]) -> str:
        path = artifact.get("path", "")
        if not path:
            return ""
        abs_path = Path(path)
        if not abs_path.is_absolute():
            abs_path = settings.RESULTS_DIR / path
        if not abs_path.exists():
            return path
        mime, _ = mimetypes.guess_type(str(abs_path))
        if not mime:
            mime = "image/png"
        try:
            encoded = base64.b64encode(abs_path.read_bytes()).decode("utf-8")
        except OSError:
            return path
        return f"data:{mime};base64,{encoded}"

    def _write_extra_artifact(self, filename: str, payload: Any, name: str) -> None:
        self.ensure_artifacts_dir()
        path = self.artifacts_dir / filename
        if path.exists():
            return
        write_json(path, payload)
        self.add_artifact(path, name=name, kind="json")

    def _normalize_checks(self, checks: Dict[str, Any]) -> Dict[str, Any]:
        normalized = dict(checks)
        query_check = dict(normalized.get("query_check", {}))
        records = query_check.get("records", [])
        if isinstance(records, list) and len(records) > 20:
            self.ensure_artifacts_dir()
            path = self.artifacts_dir / f"query_check_records_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            write_json(path, records)
            self.add_artifact(path, name="query_check_records", kind="json")
            query_check["records_artifact"] = path.relative_to(settings.RESULTS_DIR).as_posix()
            query_check["records"] = records[:20]
        failed_fields = []
        for record in records[:20]:
            if isinstance(record, dict) and not record.get("passed"):
                field = record.get("field") or record.get("label")
                if field:
                    failed_fields.append(field)
        if failed_fields:
            query_check["failed_fields"] = failed_fields
        normalized["query_check"] = {
            "total": int(query_check.get("total", 0)),
            "passed": int(query_check.get("passed", 0)),
            "failed": int(query_check.get("failed", 0)),
            "failed_fields": query_check.get("failed_fields", []),
        }
        normalized.setdefault("crud", self._crud_metrics())
        return normalized

    def _ensure_stage_records(self) -> List[Dict[str, Any]]:
        if self.stage_records:
            return self.stage_records
        records: List[Dict[str, Any]] = []
        declared = set(self.actions_declared)
        action_stage_map = {
            "NAVIGATE": ["NAVIGATE"],
            "QUERY": ["QUERY_META", "QUERY_ASSERT"],
            "CREATE": ["CREATE"],
            "UPDATE": ["UPDATE"],
            "DELETE": ["DELETE"],
            "IMPORT": ["IMPORT"],
            "EXPORT": ["EXPORT"],
            "VERIFY": ["VERIFY"],
            "CLEANUP": ["CLEANUP"],
        }
        stages: List[str] = []
        for action in ACTION_ORDER:
            if action in declared:
                stages.extend(action_stage_map.get(action, []))
        if not stages:
            stages = ["DONE"]
        for stage in STAGE_ORDER:
            if stage in stages:
                records.append(
                    {
                        "stage": stage,
                        "status": "SKIPPED",
                        "summary": "not executed",
                        "evidence": {"screenshots": [], "table_snapshots": 0, "notifications": 0},
                    }
                )
        self.stage_records = records
        return self.stage_records


def get_work_id(config) -> str:
    work_id = getattr(config, "_work_id", None)
    if work_id:
        return work_id
    work_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    setattr(config, "_work_id", work_id)
    return work_id


def get_report_context(item) -> ReportContext:
    ctx = getattr(item, "_report_context", None)
    if ctx is not None:
        return ctx
    run_id = get_work_id(item.config)
    work_id = sanitize_filename(item.nodeid)
    test_id = sanitize_filename(item.nodeid)
    artifacts_dir = settings.RESULTS_DIR / run_id / work_id
    ctx = ReportContext(
        run_id=run_id,
        work_id=work_id,
        test_id=test_id,
        nodeid=item.nodeid,
        artifacts_dir=artifacts_dir,
    )
    setattr(item, "_report_context", ctx)
    return ctx
