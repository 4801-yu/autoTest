"""
模块职责:
    ReportContext 测试过程总线，统一记录结构化报告数据，并作为 pytest-html 渲染的唯一真相源。

典型使用方式:
    report.set_paths(("基础资料", "物料列表"), "/basic-data/basic-data/material-list")
    report.set_action("查询")
    report.add_stage_record("navigate", "PASS", summary="导航完成")
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Union
import html
import json
from urllib.parse import quote

from config.settings import settings
from utils.helpers import UIAutomationError, write_json
from utils.paths import sanitize_filename


ALLOWED_ACTIONS = {"QUERY", "CREATE", "UPDATE", "DELETE", "IMPORT", "EXPORT"}
ACTION_ALIASES = {
    "查询": "QUERY",
    "新增": "CREATE",
    "创建": "CREATE",
    "编辑": "UPDATE",
    "更新": "UPDATE",
    "删除": "DELETE",
    "批量删除": "DELETE",
    "导入": "IMPORT",
    "导出": "EXPORT",
}


DETAILS_ORDER = [
    "Overview",
    "Result Summary",
    "Evidence",
    "Fields & Mapping",
    "Stages Timeline",
    "Raw Attachments",
]


LIMITS = {
    "screenshots": 6,
    "errors": 5,
    "steps": 15,
    "fields": 80,
    "failed_fields": 10,
    "primary_keys": 3,
    "raw_json_bytes": 200 * 1024,
    "raw_json_lines": 2000,
    "error_message": 2000,
    "soft_fail_message": 1000,
}


STATUS_ALIASES = {
    "PASS": "PASSED",
    "PASSED": "PASSED",
    "FAIL": "FAILED",
    "FAILED": "FAILED",
    "SKIP": "SKIPPED",
    "SKIPPED": "SKIPPED",
    "SOFT_FAIL": "SOFT_FAIL",
}


REASON_DEFAULTS = {
    "error": "UNHANDLED_EXCEPTION",
    "soft_fail": "SOFT_FAIL",
}



def _now_dt() -> datetime:
    return datetime.now()



def _now_ts() -> str:
    return _now_dt().strftime("%Y-%m-%d %H:%M:%S")



def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")



def _elapsed_ms(started_at: str, ended_at: str) -> Optional[int]:
    try:
        start = datetime.fromisoformat(started_at)
        end = datetime.fromisoformat(ended_at)
        return max(0, int((end - start).total_seconds() * 1000))
    except Exception:
        return None



def _escape(value: Any) -> str:
    return html.escape(str(value or ""))



def _safe_href(path: str) -> str:
    return quote(path, safe="/:._-#?=&%")



def _normalize_menu_path(menu_path: Union[str, Sequence[str], None]) -> List[str]:
    if not menu_path:
        return []
    if isinstance(menu_path, str):
        parts = [p.strip() for p in menu_path.split(">")]
        return [p for p in parts if p]
    return [str(p).strip() for p in menu_path if str(p).strip()]



def _normalize_action(action: str) -> str:
    if not action:
        return ""
    mapped = ACTION_ALIASES.get(action, action).upper()
    return mapped if mapped in ALLOWED_ACTIONS else mapped



def _normalize_status(status: str) -> str:
    if not status:
        return ""
    mapped = STATUS_ALIASES.get(status.upper(), status.upper())
    return mapped



def _shorten(text: str, limit: int = 200) -> str:
    if len(text) <= limit:
        return text
    return f"{text[: limit - 3]}..."



def _truncate_list(values: Sequence[Any], limit: int) -> tuple[List[Any], bool]:
    items = list(values)
    if len(items) <= limit:
        return items, False
    return items[:limit], True



def _count_evidence(artifacts: Sequence[Mapping[str, Any]], kind: str) -> int:
    return sum(1 for a in artifacts if str(a.get("kind", "")).lower() == kind.lower())



def _artifact_kind(path: Path, kind: Optional[str] = None) -> str:
    if kind:
        return kind
    suffix = path.suffix.lower()
    name = path.name.lower()
    if name == "context.json":
        return "context"
    if name == "smoke_action.json":
        return "smoke_action"
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        return "screenshot"
    if suffix in {".json"}:
        return "json"
    return "artifact"



def _default_result_summary(action: str) -> Dict[str, Any]:
    normalized_action = _normalize_action(action)
    summary: Dict[str, Any] = {
        "final_status": "",
        "action": normalized_action,
        "message": "",
        "repro": {
            "query_path": "",
            "url": "",
            "primary_keys": [],
            "criteria": {},
        },
        "checks": {},
        "last_failure": {
            "stage": "",
            "reason_code": "",
            "last_step": "",
            "short_error_message": "",
        },
    }

    if normalized_action == "QUERY":
        summary["checks"] = {
            "query_check": {
                "total": 0,
                "passed": 0,
                "failed": 0,
                "failed_fields": [],
            }
        }
    elif normalized_action:
        summary["checks"] = {
            "crud_check": {
                "assert_points": [],
                "created_keys": {},
                "changed_field": "",
                "expected_value": "",
            }
        }
    return summary



def _merge_dict(base: Dict[str, Any], override: Mapping[str, Any]) -> Dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(result.get(key), Mapping):
            result[key] = _merge_dict(dict(result[key]), value)
        else:
            result[key] = value
    return result



def _is_failure_status(status: str) -> bool:
    return _normalize_status(status) in {"FAILED", "SKIPPED"}



@dataclass
class ReportContext:
    work_id: str
    test_id: str
    nodeid: str
    display_name: str = ""
    test_title: str = ""
    page: Dict[str, Any] = field(default_factory=lambda: {"menu_path": [], "query_path": "", "url": ""})
    action: str = ""
    actions: List[str] = field(default_factory=list)
    result_summary: Dict[str, Any] = field(default_factory=dict)
    stage_records: List[Dict[str, Any]] = field(default_factory=list)
    capabilities: Dict[str, bool] = field(default_factory=dict)
    generated_data: Dict[str, Any] = field(default_factory=dict)
    fields: Dict[str, List[str]] = field(default_factory=lambda: {"form": [], "table": [], "query": []})
    mapping_diagnostics: Dict[str, Any] = field(
        default_factory=lambda: {"missing_in_table": [], "similar_candidates": {}, "strategy_used": ""}
    )
    steps: List[Dict[str, Any]] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    dialogs: List[Dict[str, Any]] = field(default_factory=list)
    notifications: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    soft_fails: List[Dict[str, Any]] = field(default_factory=list)
    artifacts_dir: Path = field(default_factory=Path)
    artifacts: List[Dict[str, Any]] = field(default_factory=list)
    started_at: str = field(default_factory=lambda: _iso(_now_dt()))
    ended_at: str = ""
    duration_ms: Optional[int] = None
    final_status: str = ""
    current_stage: str = ""

    def ensure_artifacts_dir(self) -> None:
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------- 基础元信息 -------------------------
    def set_paths(self, menu_path: Union[str, Sequence[str]], query_path: Optional[str] = None) -> None:
        normalized = _normalize_menu_path(menu_path)
        self.page["menu_path"] = normalized
        if query_path is not None:
            self.page["query_path"] = query_path or ""

    def set_page_url(self, url: str) -> None:
        self.page["url"] = url or ""

    def set_display_name(self, display_name: str) -> None:
        self.display_name = display_name or ""
        self.test_title = self.display_name
        if display_name and not self.page.get("menu_path"):
            self.page["menu_path"] = _normalize_menu_path(display_name)

    def set_action(self, action: str) -> None:
        normalized = _normalize_action(action)
        self.action = normalized
        if normalized:
            if normalized not in self.actions:
                self.actions.append(normalized)
            if not self.result_summary:
                self.result_summary = _default_result_summary(normalized)
            else:
                self.result_summary.setdefault("action", normalized)

    def set_actions(self, actions: Iterable[str]) -> None:
        normalized_actions = []
        for action in actions or []:
            normalized = _normalize_action(str(action))
            if normalized and normalized not in normalized_actions:
                normalized_actions.append(normalized)
        self.actions = normalized_actions
        if normalized_actions and not self.action:
            self.set_action(normalized_actions[0])

    def add_action(self, action: str) -> None:
        normalized = _normalize_action(action)
        if not normalized:
            return
        if normalized not in self.actions:
            self.actions.append(normalized)
        if not self.action:
            self.set_action(normalized)

    def set_stage(self, stage: str) -> None:
        self.current_stage = stage or ""

    # ------------------------- 结构化数据 -------------------------
    def set_capabilities(self, capabilities: Mapping[str, bool]) -> None:
        self.capabilities = dict(capabilities or {})

    def add_data(self, data: Mapping[str, Any]) -> None:
        if not data:
            return
        self.generated_data.update(dict(data))

    def add_fields(self, category: str, values: Sequence[str]) -> None:
        if not values:
            return
        if category not in self.fields:
            self.fields[category] = []
        existing = set(self.fields[category])
        for value in values:
            text = str(value).strip()
            if text and text not in existing:
                self.fields[category].append(text)
                existing.add(text)

    def set_mapping_diagnostics(self, diagnostics: Mapping[str, Any]) -> None:
        base = {
            "missing_in_table": [],
            "similar_candidates": {},
            "strategy_used": "",
        }
        self.mapping_diagnostics = _merge_dict(base, diagnostics or {})

    def _struct_event(
        self,
        message: str,
        *,
        stage: Optional[str] = None,
        reason_code: str,
        details: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        return {
            "ts": _now_ts(),
            "stage": stage or self.current_stage or "",
            "reason_code": reason_code,
            "message": message,
            "details": dict(details or {}),
        }

    def add_soft_fail(
        self,
        message: Union[str, Mapping[str, Any]],
        *,
        stage: Optional[str] = None,
        reason_code: Optional[str] = None,
        details: Optional[Mapping[str, Any]] = None,
    ) -> None:
        if isinstance(message, Mapping):
            payload = dict(message)
            payload.setdefault("ts", _now_ts())
            payload.setdefault("stage", stage or self.current_stage or "")
            payload.setdefault("reason_code", reason_code or payload.get("reason_code") or REASON_DEFAULTS["soft_fail"])
            payload.setdefault("message", str(payload.get("message", "")))
            payload.setdefault("details", payload.get("details") or {})
            self.soft_fails.append(payload)
            return

        text = str(message or "").strip()
        if not text:
            return
        event = self._struct_event(
            _shorten(text, LIMITS["soft_fail_message"]),
            stage=stage,
            reason_code=(reason_code or REASON_DEFAULTS["soft_fail"]).upper(),
            details=details,
        )
        self.soft_fails.append(event)

    def add_error(
        self,
        error: Union[str, Exception, UIAutomationError, Mapping[str, Any]],
        *,
        stage: Optional[str] = None,
        reason_code: Optional[str] = None,
        details: Optional[Mapping[str, Any]] = None,
    ) -> None:
        """
        记录错误信息（统一异常出口）。

        注意：reason_code 为稳定枚举；若未提供则使用异常自身 code 或默认值。
        """
        if isinstance(error, Mapping):
            payload = dict(error)
            payload.setdefault("ts", _now_ts())
            payload.setdefault("stage", stage or self.current_stage or "")
            payload.setdefault("reason_code", reason_code or payload.get("reason_code") or REASON_DEFAULTS["error"])
            payload.setdefault("message", str(payload.get("message", "")))
            payload.setdefault("details", payload.get("details") or {})
            self.errors.append(payload)
            return

        if isinstance(error, UIAutomationError):
            payload = self._struct_event(
                error.message,
                stage=stage or error.context.get("stage") if isinstance(error.context, Mapping) else stage,
                reason_code=(reason_code or error.code or REASON_DEFAULTS["error"]).upper(),
                details={
                    "context": error.context,
                    "url": error.url,
                    "screenshot_path": error.screenshot_path,
                    **(details or {}),
                },
            )
            if error.url:
                self.set_page_url(error.url)
            if error.screenshot_path:
                try:
                    self.add_artifact(Path(error.screenshot_path), kind="screenshot", stage=payload["stage"])
                except Exception:
                    pass
            self.errors.append(payload)
            return

        if error:
            text = _shorten(str(error), LIMITS["error_message"])
            payload = self._struct_event(
                text,
                stage=stage,
                reason_code=(reason_code or REASON_DEFAULTS["error"]).upper(),
                details=details,
            )
            self.errors.append(payload)

    def add_step(self, name: str, data: Mapping[str, Any]) -> None:
        """
        记录步骤信息，并标准化为可用于 Evidence/Timeline 的结构。
        """
        payload = dict(data or {})
        outcome = str(payload.get("result") or payload.get("outcome") or "INFO").upper()
        duration_ms = payload.get("duration_ms")
        if duration_ms is None and payload.get("elapsed_ms") is not None:
            duration_ms = payload.get("elapsed_ms")
        try:
            duration_ms = int(duration_ms) if duration_ms is not None else None
        except Exception:
            duration_ms = None

        record = {
            "ts": _now_ts(),
            "stage": self.current_stage or "",
            "step_name": str(name or ""),
            "outcome": outcome,
            "duration_ms": duration_ms,
            "message": str(payload.get("error") or payload.get("message") or ""),
            "details": payload,
        }
        self.steps.append(record)

    def add_field_action(self, action: str, label: str, value: Any, control_type: str, result: str) -> None:
        payload = {
            "action": action,
            "label": label,
            "value": value,
            "control_type": control_type,
            "result": result,
        }
        self.add_step("field.action", payload)

    def add_table_snapshot(self, columns: List[str], rows_preview: List[Dict[str, Any]]) -> None:
        self.tables.append({"columns": columns, "rows_preview": rows_preview})

    def add_dialog_action(self, title: str, action: str, detail: Dict[str, Any]) -> None:
        self.dialogs.append({"title": title, "action": action, "detail": detail})

    def add_notification(self, title: str, message: str, level: str) -> None:
        self.notifications.append({"title": title, "message": message, "level": level})

    # ------------------------- Artifacts -------------------------
    def _relative_artifact_path(self, path: Path) -> str:
        try:
            relative = path.relative_to(settings.RESULTS_DIR)
            return relative.as_posix()
        except ValueError:
            return path.as_posix()

    def add_artifact(
        self,
        path: Path,
        *,
        kind: Optional[str] = None,
        stage: Optional[str] = None,
        name: Optional[str] = None,
        ts: Optional[str] = None,
    ) -> None:
        relative_path = self._relative_artifact_path(path)
        if any(a.get("path") == relative_path for a in self.artifacts):
            return
        record = {
            "ts": ts or _now_ts(),
            "kind": _artifact_kind(path, kind=kind),
            "name": name or path.name,
            "path": relative_path,
            "stage": stage or self.current_stage or "",
        }
        self.artifacts.append(record)

    def write_smoke_action(self, payload: Mapping[str, Any]) -> Path:
        self.ensure_artifacts_dir()
        path = self.artifacts_dir / "smoke_action.json"
        write_json(path, dict(payload))
        self.add_artifact(path, kind="smoke_action", stage=self.current_stage or "result")
        return path

    # ------------------------- Result & Stage records -------------------------
    def set_result_summary(self, summary: Mapping[str, Any]) -> None:
        base = _default_result_summary(self.action)
        self.result_summary = _merge_dict(base, summary or {})

    def add_stage_record(
        self,
        stage: str,
        status: str,
        *,
        summary: str = "",
        started_at: Optional[str] = None,
        ended_at: Optional[str] = None,
        elapsed_ms: Optional[int] = None,
        evidence_counts: Optional[Mapping[str, int]] = None,
        error: Optional[Mapping[str, Any]] = None,
    ) -> None:
        started = started_at or _iso(_now_dt())
        ended = ended_at or started
        elapsed = elapsed_ms if elapsed_ms is not None else _elapsed_ms(started, ended)
        evidence = {
            "screenshots": _count_evidence(self.artifacts, "screenshot"),
            "table_snapshots": len(self.tables),
            "notifications": len(self.notifications),
        }
        evidence = _merge_dict(evidence, evidence_counts or {})
        record = {
            "stage": stage,
            "status": status.upper() if status else "",
            "summary": summary,
            "started_at": started,
            "ended_at": ended,
            "elapsed_ms": elapsed if elapsed is not None else 0,
            "evidence_counts": evidence,
            "error": dict(error or {}),
        }
        self.stage_records.append(record)

    def set_stage_records(self, records: Sequence[Mapping[str, Any]]) -> None:
        self.stage_records = []
        for record in records or []:
            self.add_stage_record(
                record.get("stage", ""),
                record.get("status", ""),
                summary=str(record.get("summary", "")),
                started_at=record.get("started_at"),
                ended_at=record.get("ended_at"),
                elapsed_ms=record.get("elapsed_ms"),
                evidence_counts=record.get("evidence_counts"),
                error=record.get("error"),
            )

    def _ensure_stage_records(self) -> None:
        if self.stage_records:
            return
        status = "PASS"
        if self.final_status == "FAILED":
            status = "FAIL"
        elif self.final_status == "SKIPPED":
            status = "SKIP"
        summary = self.result_summary.get("message") if self.result_summary else ""
        self.add_stage_record("test.call", status, summary=summary or "")

    def set_final_status(self, status: str, *, duration_s: Optional[float] = None, url: str = "") -> None:
        normalized = _normalize_status(status)
        if normalized == "PASSED" and self.soft_fails and not self.errors:
            normalized = "SOFT_FAIL"
        self.final_status = normalized or self.final_status or ""
        if duration_s is not None:
            try:
                self.duration_ms = max(0, int(float(duration_s) * 1000))
            except Exception:
                self.duration_ms = None
        if url:
            self.set_page_url(url)
        self._ensure_result_summary_defaults()
        self._ensure_stage_records()

    # ------------------------- 输出结构 -------------------------
    def finalize(self) -> None:
        if not self.ended_at:
            self.ended_at = _iso(_now_dt())
        if self.duration_ms is None:
            self.duration_ms = _elapsed_ms(self.started_at, self.ended_at)
        self._ensure_result_summary_defaults()
        self._ensure_stage_records()

    def _ensure_result_summary_defaults(self) -> None:
        base = _default_result_summary(self.action)
        current = self.result_summary or {}
        merged = _merge_dict(base, current)
        merged["final_status"] = self.final_status or merged.get("final_status") or ""
        merged["action"] = self.action or merged.get("action") or ""
        merged["repro"]["query_path"] = self.page.get("query_path", "")
        merged["repro"]["url"] = self.page.get("url", "")

        primary_keys = merged["repro"].get("primary_keys") or []
        if not primary_keys:
            derived = self._derive_primary_keys()
            merged["repro"]["primary_keys"] = derived
        else:
            merged["repro"]["primary_keys"] = list(primary_keys)[: LIMITS["primary_keys"]]

        if not merged["message"]:
            merged["message"] = self._default_message()

        if _is_failure_status(self.final_status):
            merged["last_failure"] = self._derive_last_failure()
        else:
            merged["last_failure"] = _default_result_summary(self.action)["last_failure"]

        self.result_summary = merged

    def _derive_primary_keys(self) -> List[Dict[str, str]]:
        if not self.generated_data:
            return []
        preferred_keys = [k for k in self.generated_data.keys() if any(x in k for x in ["编码", "名称", "单号", "编号", "code", "name", "no"])]
        keys = preferred_keys or list(self.generated_data.keys())
        primary_keys: List[Dict[str, str]] = []
        for key in keys:
            value = self.generated_data.get(key)
            if value is None or value == "":
                continue
            primary_keys.append({"key": str(key), "value": str(value)})
            if len(primary_keys) >= LIMITS["primary_keys"]:
                break
        return primary_keys

    def _default_message(self) -> str:
        if self.final_status == "FAILED":
            last_error = self.errors[-1]["message"] if self.errors else "测试失败"
            return _shorten(last_error)
        if self.final_status == "SKIPPED":
            reason = self.soft_fails[-1]["message"] if self.soft_fails else "测试跳过"
            return _shorten(reason)
        if self.final_status == "SOFT_FAIL":
            reason = self.soft_fails[-1]["message"] if self.soft_fails else "存在 soft-fail"
            return _shorten(reason)
        return "执行完成"

    def _derive_last_failure(self) -> Dict[str, str]:
        last_error = self.errors[-1] if self.errors else {}
        last_soft = self.soft_fails[-1] if self.soft_fails else {}
        source = last_error or last_soft
        last_step = self.steps[-1]["step_name"] if self.steps else ""
        message = str(source.get("message", ""))
        return {
            "stage": str(source.get("stage", "")),
            "reason_code": str(source.get("reason_code", "")),
            "last_step": last_step,
            "short_error_message": _shorten(message),
        }

    def _counts(self) -> Dict[str, Any]:
        return {
            "errors_count": len(self.errors),
            "soft_fails_count": len(self.soft_fails),
            "artifacts_count": len(self.artifacts),
            "fields_count": {
                "form": len(self.fields.get("form", [])),
                "query": len(self.fields.get("query", [])),
                "table": len(self.fields.get("table", [])),
            },
        }

    def to_dict(self) -> Dict[str, Any]:
        self._ensure_result_summary_defaults()
        counts = self._counts()
        return {
            "work_id": self.work_id,
            "test_id": self.test_id,
            "nodeid": self.nodeid,
            "display_name": self.display_name,
            "test_title": self.test_title or self.display_name,
            "page": {
                "menu_path": list(self.page.get("menu_path", [])),
                "query_path": self.page.get("query_path", ""),
                "url": self.page.get("url", ""),
            },
            "action": self.action,
            "actions": list(self.actions),
            "final_status": self.final_status,
            "duration_ms": self.duration_ms or 0,
            "result_summary": self.result_summary,
            "stage_records": list(self.stage_records),
            "fields": self.fields,
            "mapping_diagnostics": self.mapping_diagnostics,
            "capabilities": self.capabilities,
            "generated_data": self.generated_data,
            "errors": self.errors,
            "soft_fails": self.soft_fails,
            "artifacts_dir": str(self.artifacts_dir),
            "artifacts": self.artifacts,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "counts": counts,
            "steps": self.steps,
            "tables": self.tables,
            "dialogs": self.dialogs,
            "notifications": self.notifications,
        }

    def write_context(self) -> Path:
        self.ensure_artifacts_dir()
        path = self.artifacts_dir / "context.json"
        write_json(path, self.to_dict())
        self.add_artifact(path, kind="context", stage="context", ts=self.ended_at or _now_ts())
        return path

    # ------------------------- Summary columns -------------------------
    def _path_for_summary(self) -> str:
        menu_path = self.page.get("menu_path") or _normalize_menu_path(self.display_name)
        return " > ".join(menu_path)

    def to_user_properties(self) -> List[tuple[str, str]]:
        path_value = self._path_for_summary()
        query_value = self.page.get("query_path", "")
        action_value = self.action or (self.actions[0] if self.actions else "")
        props = [
            ("PATH", path_value),
            ("QUERY", query_value),
            ("ACTION", action_value),
        ]
        if self.display_name:
            props.append(("DISPLAY_NAME", self.display_name))
        return props

    # ------------------------- HTML 渲染 -------------------------
    def _details_block(self, title: str, body_html: str, *, open_by_default: bool) -> str:
        open_attr = " open" if open_by_default else ""
        return f"<details{open_attr}><summary>{_escape(title)}</summary>{body_html}</details>"

    def _render_kv_table(self, rows: Sequence[Union[tuple[str, Any], tuple[str, Any, bool]]]) -> str:
        rendered_rows: List[str] = []
        for row in rows:
            if len(row) == 3:
                key, value, is_raw = row  # type: ignore[misc]
            else:
                key, value = row  # type: ignore[misc]
                is_raw = False
            cell_value = str(value or "") if is_raw else _escape(value)
            rendered_rows.append(f"<tr><th>{_escape(key)}</th><td>{cell_value}</td></tr>")
        cells = "".join(rendered_rows)
        return f"<table class='report-kv'><tbody>{cells}</tbody></table>"

    def _render_table(self, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
        head = "".join(f"<th>{_escape(h)}</th>" for h in headers)
        body_rows = []
        for row in rows:
            cols = "".join(f"<td>{_escape(col)}</td>" for col in row)
            body_rows.append(f"<tr>{cols}</tr>")
        body = "".join(body_rows)
        return f"<table class='report-table'><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    def _render_empty(self, label: str = "empty") -> str:
        return f"<div class='report-empty'>{_escape(label)}</div>"

    def _render_overview(self) -> str:
        counts = self._counts()
        metrics = {
            "errors_count": counts["errors_count"],
            "soft_fails_count": counts["soft_fails_count"],
            "artifacts_count": counts["artifacts_count"],
            "fields_count": counts["fields_count"],
        }
        rows = [
            ("Status", self.final_status),
            ("PATH", self._path_for_summary()),
            ("QUERY", self.page.get("query_path", "")),
            ("ACTION", self.action),
            ("URL", self.page.get("url", "")),
            ("Duration(ms)", self.duration_ms or 0),
            ("Metrics", json.dumps(metrics, ensure_ascii=False)),
        ]
        return self._render_kv_table(rows)

    def _render_result_summary(self) -> str:
        rs = self.result_summary or _default_result_summary(self.action)
        repro = rs.get("repro", {})
        last_failure = rs.get("last_failure", {})
        checks = rs.get("checks", {})
        parts = [
            self._render_kv_table(
                [
                    ("final_status", rs.get("final_status", "")),
                    ("action", rs.get("action", "")),
                    ("message", rs.get("message", "")),
                ]
            ),
            "<h4>repro</h4>",
            self._render_repro(repro),
            "<h4>checks</h4>",
            self._render_checks(rs.get("action", ""), checks),
            "<h4>last_failure</h4>",
            self._render_last_failure(last_failure),
        ]
        return "".join(parts)

    def _render_repro(self, repro: Mapping[str, Any]) -> str:
        primary_keys = repro.get("primary_keys") or []
        primary_keys, pk_truncated = _truncate_list(primary_keys, LIMITS["primary_keys"])
        pk_table = self._render_primary_keys(primary_keys)
        if pk_truncated:
            pk_table += "<div class='report-note'>primary_keys truncated</div>"
        rows = [
            ("query_path", repro.get("query_path", "")),
            ("url", repro.get("url", "")),
            ("criteria", json.dumps(repro.get("criteria", {}), ensure_ascii=False)),
            ("primary_keys", pk_table, True),
        ]
        return self._render_kv_table(rows)

    def _render_primary_keys(self, primary_keys: Sequence[Mapping[str, Any]]) -> str:
        if not primary_keys:
            return _escape("empty")
        rows = [(pk.get("key", ""), pk.get("value", "")) for pk in primary_keys]
        return self._render_table(["key", "value"], rows)

    def _render_checks(self, action: str, checks: Mapping[str, Any]) -> str:
        normalized_action = _normalize_action(action)
        if normalized_action == "QUERY":
            query_check = checks.get("query_check") or {}
            failed_fields = query_check.get("failed_fields") or []
            failed_fields, truncated = _truncate_list(failed_fields, LIMITS["failed_fields"])
            failed_fields_text = json.dumps(failed_fields, ensure_ascii=False)
            if truncated:
                failed_fields_text += " (truncated)"
            return self._render_kv_table(
                [
                    ("total", query_check.get("total", 0)),
                    ("passed", query_check.get("passed", 0)),
                    ("failed", query_check.get("failed", 0)),
                    ("failed_fields", failed_fields_text),
                ]
            )

        crud_check = checks.get("crud_check") or {}
        assert_points = crud_check.get("assert_points") or []
        assert_points, truncated = _truncate_list(assert_points, LIMITS["steps"])
        assert_points_text = json.dumps(assert_points, ensure_ascii=False)
        if truncated:
            assert_points_text += " (truncated)"
        return self._render_kv_table(
            [
                ("assert_points", assert_points_text),
                ("created_keys", json.dumps(crud_check.get("created_keys", {}), ensure_ascii=False)),
                ("changed_field", crud_check.get("changed_field", "")),
                ("expected_value", crud_check.get("expected_value", "")),
            ]
        )

    def _render_last_failure(self, last_failure: Mapping[str, Any]) -> str:
        if not _is_failure_status(self.final_status):
            return self._render_empty()
        return self._render_kv_table(
            [
                ("stage", last_failure.get("stage", "")),
                ("reason_code", last_failure.get("reason_code", "")),
                ("last_step", last_failure.get("last_step", "")),
                ("short_error_message", last_failure.get("short_error_message", "")),
            ]
        )

    def _render_screenshots(self) -> str:
        screenshots = [a for a in self.artifacts if a.get("kind") == "screenshot"]
        screenshots, truncated = _truncate_list(screenshots, LIMITS["screenshots"])
        if not screenshots:
            return self._render_empty()
        thumbs = []
        for art in screenshots:
            path = art.get("path", "")
            href = _safe_href(path)
            name = art.get("name", path)
            thumbs.append(
                "".join(
                    [
                        "<a class='report-thumb' target='_blank' rel='noopener' href='",
                        href,
                        "'>",
                        "<img loading='lazy' src='",
                        href,
                        "' alt='",
                        _escape(name),
                        "' style='max-height:160px;max-width:240px;margin:4px;border:1px solid #ddd;' />",
                        "</a>",
                    ]
                )
            )
        note = "<div class='report-note'>screenshots truncated</div>" if truncated else ""
        return f"<div class='report-screenshots'>{''.join(thumbs)}</div>{note}"

    def _link_for_kind(self, kind: str) -> str:
        for art in self.artifacts:
            if art.get("kind") == kind:
                path = art.get("path", "")
                href = _safe_href(path)
                return f"<a target='_blank' rel='noopener' href='{href}'>{_escape(art.get('name', path))}</a>"
        return "empty"

    def _render_events(self, events: Sequence[Mapping[str, Any]], limit: int) -> str:
        items, truncated = _truncate_list(events, limit)
        if not items:
            return self._render_empty()
        rows = [
            (
                e.get("ts", ""),
                e.get("stage", ""),
                e.get("reason_code", ""),
                _shorten(str(e.get("message", "")), 160),
            )
            for e in items
        ]
        table = self._render_table(["time", "stage", "reason_code", "message"], rows)
        if truncated:
            table += "<div class='report-note'>truncated</div>"
        return table

    def _render_steps(self) -> str:
        steps, truncated = _truncate_list(self.steps, LIMITS["steps"])
        if not steps:
            return self._render_empty()
        rows = [
            (
                s.get("stage", ""),
                s.get("step_name", ""),
                s.get("outcome", ""),
                s.get("duration_ms", "") if s.get("duration_ms") is not None else "",
            )
            for s in steps
        ]
        table = self._render_table(["stage", "step_name", "outcome", "duration_ms"], rows)
        if truncated:
            table += "<div class='report-note'>steps truncated</div>"
        return table

    def _render_evidence(self) -> str:
        blocks = [
            "<h4>Screenshots</h4>",
            self._render_screenshots(),
            "<h4>Key Artifacts</h4>",
            self._render_kv_table(
                [
                    ("context.json", self._link_for_kind("context"), True),
                    ("smoke_action.json", self._link_for_kind("smoke_action"), True),
                ]
            ),
            "<h4>Recent Errors</h4>",
            self._render_events(list(reversed(self.errors)), LIMITS["errors"]),
            "<h4>Recent Steps</h4>",
            self._render_steps(),
        ]
        return "".join(blocks)

    def _render_fields(self) -> str:
        parts = [
            self._render_field_group("query fields", self.fields.get("query", [])),
            self._render_field_group("form fields", self.fields.get("form", [])),
            self._render_field_group("table columns", self.fields.get("table", [])),
            "<h4>Mapping diagnostics</h4>",
            self._render_kv_table(
                [
                    ("missing_in_table", json.dumps(self.mapping_diagnostics.get("missing_in_table", []), ensure_ascii=False)),
                    ("similar_candidates", json.dumps(self.mapping_diagnostics.get("similar_candidates", {}), ensure_ascii=False)),
                    ("strategy_used", self.mapping_diagnostics.get("strategy_used", "")),
                ]
            ),
        ]
        return "".join(parts)

    def _render_field_group(self, title: str, values: Sequence[str]) -> str:
        items, truncated = _truncate_list(values, LIMITS["fields"])
        header = f"<h4>{_escape(title)} (count={len(values)})</h4>"
        if not items:
            return header + self._render_empty()
        body = "<ul>" + "".join(f"<li>{_escape(v)}</li>" for v in items) + "</ul>"
        if truncated:
            body += "<div class='report-note'>fields truncated</div>"
        return header + body

    def _render_stage_records(self) -> str:
        if not self.stage_records:
            return self._render_empty()
        rows = []
        for record in self.stage_records:
            error = record.get("error") or {}
            error_text = ""
            if error:
                error_text = f"{error.get('reason_code', '')}: {error.get('message', '')}"
            rows.append(
                (
                    record.get("stage", ""),
                    record.get("status", ""),
                    _shorten(str(record.get("summary", "")), 120),
                    record.get("started_at", ""),
                    record.get("ended_at", ""),
                    record.get("elapsed_ms", 0),
                    json.dumps(record.get("evidence_counts", {}), ensure_ascii=False),
                    error_text,
                )
            )
        headers = [
            "stage",
            "status",
            "summary",
            "started_at",
            "ended_at",
            "elapsed_ms",
            "evidence_counts",
            "error",
        ]
        return self._render_table(headers, rows)

    def _render_artifacts_table(self) -> str:
        if not self.artifacts:
            return self._render_empty()
        rows = []
        for art in self.artifacts:
            path = art.get("path", "")
            href = _safe_href(path)
            link = f"<a target='_blank' rel='noopener' href='{href}'>{_escape(path)}</a>"
            rows.append(
                (
                    _escape(art.get("ts", "")),
                    _escape(art.get("kind", "")),
                    _escape(art.get("name", "")),
                    link,
                    _escape(art.get("stage", "")),
                )
            )
        headers = ["ts", "kind", "name", "path", "stage"]
        head = "".join(f"<th>{_escape(h)}</th>" for h in headers)
        body_rows = []
        for row in rows:
            cols = "".join(f"<td>{col}</td>" for col in row)
            body_rows.append(f"<tr>{cols}</tr>")
        body = "".join(body_rows)
        return f"<table class='report-table'><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    def _render_raw_json(self) -> str:
        data = self.to_dict()
        raw = json.dumps(data, ensure_ascii=False, indent=2)
        truncated = False
        if len(raw.encode("utf-8")) > LIMITS["raw_json_bytes"]:
            raw = raw.encode("utf-8")[: LIMITS["raw_json_bytes"]].decode("utf-8", errors="ignore")
            truncated = True
        lines = raw.splitlines()
        if len(lines) > LIMITS["raw_json_lines"]:
            raw = "\n".join(lines[: LIMITS["raw_json_lines"]])
            truncated = True
        note = "\n...truncated..." if truncated else ""
        return f"<pre>{_escape(raw + note)}</pre>"

    def _render_raw_attachments(self) -> str:
        parts = [
            "<h4>Artifacts</h4>",
            self._render_artifacts_table(),
            "<h4>Key JSON</h4>",
            self._render_kv_table(
                [
                    ("context.json", self._link_for_kind("context"), True),
                    ("smoke_action.json", self._link_for_kind("smoke_action"), True),
                ]
            ),
            "<h4>Context preview</h4>",
            self._render_raw_json(),
        ]
        return "".join(parts)

    def to_html_details(self) -> str:
        self.finalize()
        open_failure = _is_failure_status(self.final_status)
        blocks = {
            "Overview": self._render_overview(),
            "Result Summary": self._render_result_summary(),
            "Evidence": self._render_evidence(),
            "Fields & Mapping": self._render_fields(),
            "Stages Timeline": self._render_stage_records(),
            "Raw Attachments": self._render_raw_attachments(),
        }
        open_rules = {
            "Overview": True,
            "Result Summary": True,
            "Evidence": open_failure,
            "Fields & Mapping": open_failure,
            "Stages Timeline": open_failure,
            "Raw Attachments": False,
        }
        return "".join(self._details_block(title, blocks[title], open_by_default=open_rules[title]) for title in DETAILS_ORDER)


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
    work_id = get_work_id(item.config)
    test_id = sanitize_filename(item.nodeid)
    artifacts_dir = settings.RESULTS_DIR / work_id / test_id
    ctx = ReportContext(
        work_id=work_id,
        test_id=test_id,
        nodeid=item.nodeid,
        artifacts_dir=artifacts_dir,
    )
    setattr(item, "_report_context", ctx)
    return ctx
