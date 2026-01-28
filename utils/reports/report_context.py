"""
模块职责:
    ReportContext 测试过程总线，统一记录步骤、字段、表格、弹窗、通知与错误。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union
import html
import json
import shutil

from config.settings import settings
from utils.helpers import UIAutomationError, write_json
from utils.paths import decode_u_escapes, sanitize_filename


def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _format_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _normalize_path(path: Union[str, Path]) -> str:
    try:
        p = Path(path)
        relative = p.relative_to(settings.RESULTS_DIR)
        return relative.as_posix()
    except Exception:
        return str(path)


def _menu_to_text(menu_path: Union[str, List[str], tuple[str, ...]]) -> str:
    if isinstance(menu_path, str):
        return menu_path
    return " > ".join([str(item) for item in (menu_path or []) if item])


@dataclass
class ReportContext:
    work_id: str
    test_id: str
    nodeid: str

    display_name: str = ""
    test_title: str = ""
    menu_path: str = ""
    query_path: str = ""
    page_url: str = ""

    action: str = ""
    actions: List[str] = field(default_factory=list)
    final_status: str = ""
    result: Dict[str, Any] = field(default_factory=dict)

    capabilities: Dict[str, bool] = field(default_factory=dict)
    generated_data: Dict[str, Any] = field(default_factory=dict)
    fields: Dict[str, List[Any]] = field(default_factory=lambda: {"form": [], "table": [], "query": []})

    stage: str = ""
    stage_records: List[Dict[str, Any]] = field(default_factory=list)

    steps: List[Dict[str, Any]] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    dialogs: List[Dict[str, Any]] = field(default_factory=list)
    notifications: List[Dict[str, Any]] = field(default_factory=list)
    wait_records: List[Dict[str, Any]] = field(default_factory=list)
    mutation_records: List[Dict[str, Any]] = field(default_factory=list)
    unique_hints: List[str] = field(default_factory=list)

    errors: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[Dict[str, Any]] = field(default_factory=list)
    soft_fails: List[str] = field(default_factory=list)

    artifacts_dir: Path = field(default_factory=Path)
    artifacts: List[Dict[str, Any]] = field(default_factory=list)

    started_at: str = field(default_factory=_now_ts)
    ended_at: str = ""

    _html_builder: Optional[Callable[["ReportContext"], str]] = field(default=None, init=False, repr=False)
    _base_results_dir: Path = field(default_factory=Path, init=False, repr=False)

    def __post_init__(self) -> None:
        self._base_results_dir = settings.RESULTS_DIR / self.work_id
        if not self.artifacts_dir:
            default_name = sanitize_filename(self.test_id or self.nodeid, max_len=120)
            self.artifacts_dir = self._base_results_dir / default_name

    def ensure_artifacts_dir(self) -> None:
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    # ---------------- 基础设置 ----------------
    def set_paths(self, menu_path: Union[str, List[str], tuple[str, ...]], query_path: Optional[str] = None) -> None:
        self.menu_path = _menu_to_text(menu_path)
        if query_path is not None:
            self.query_path = query_path or ""

    def set_page_url(self, url: str) -> None:
        self.page_url = url or ""

    def set_display_name(self, display_name: str) -> None:
        self.display_name = display_name or ""
        self.test_title = self.display_name
        self._refresh_artifacts_dir()

    def set_actions(self, actions: List[str]) -> None:
        self.actions = list(dict.fromkeys(actions))
        if actions:
            self.action = actions[0]
        self._refresh_artifacts_dir()

    def add_action(self, action: str) -> None:
        if action and action not in self.actions:
            self.actions.append(action)

    def set_action(self, action: str) -> None:
        self.action = action or ""
        if action:
            self.add_action(action)
        self._refresh_artifacts_dir()

    def set_final_status(self, status: str) -> None:
        self.final_status = status or ""

    def set_result(self, result: Dict[str, Any]) -> None:
        self.result = dict(result or {})
        if result:
            self.final_status = result.get("final_status", self.final_status)

    def set_stage(self, stage_name: str) -> None:
        self.stage = stage_name or ""

    # ---------------- 报告数据 ----------------
    def add_stage_record(
        self,
        stage_name: str,
        status: str,
        summary: str,
        *,
        error: Optional[Dict[str, Any]] = None,
        duration_ms: int = 0,
        result: Optional[Dict[str, Any]] = None,
    ) -> None:
        record = {
            "stage_name": stage_name,
            "status": status,
            "summary": summary,
            "duration_ms": duration_ms,
            "error": error or {},
        }
        if result:
            record["result"] = result
        self.stage_records.append(record)

    def set_capabilities(self, capabilities: Dict[str, bool]) -> None:
        self.capabilities = dict(capabilities or {})

    def add_data(self, data: Dict[str, Any]) -> None:
        if not data:
            return
        self.generated_data.update(data)

    def add_fields(self, category: str, values: List[Any]) -> None:
        if not values:
            return
        if category not in self.fields:
            self.fields[category] = []

        def _key(val: Any) -> str:
            if isinstance(val, dict):
                return json.dumps(val, ensure_ascii=False, sort_keys=True)
            return str(val)

        existing = set(_key(v) for v in self.fields[category])
        for value in values:
            key = _key(value)
            if key in existing:
                continue
            self.fields[category].append(value)
            existing.add(key)

    def add_soft_fail(self, message: str) -> None:
        if message:
            self.soft_fails.append(message)

    def add_warning(self, warning: Union[str, Dict[str, Any]]) -> None:
        if isinstance(warning, dict):
            payload = warning
        else:
            payload = {"message": str(warning)}
        self.warnings.append(payload)

    def add_error(self, error: Union[str, Exception, UIAutomationError, Dict[str, Any]]) -> None:
        if isinstance(error, dict):
            self.errors.append(error)
            return
        if isinstance(error, UIAutomationError):
            self.errors.append(
                {
                    "message": error.message,
                    "code": error.code,
                    "context": error.context,
                    "url": error.url,
                    "screenshot_path": error.screenshot_path,
                }
            )
            return
        if isinstance(error, Exception):
            code = getattr(error, "code", "")
            context = getattr(error, "context", {})
            self.errors.append({"message": str(error), "code": code, "context": context})
            return
        if error:
            self.errors.append({"message": str(error)})

    def add_step(self, name: str, data: Dict[str, Any]) -> None:
        self.steps.append({"name": name, "data": data})

    def add_wait_record(
        self,
        name: str,
        *,
        duration_ms: int,
        timeout_ms: int,
        result: str,
        reason: str = "",
        detail: Optional[Dict[str, Any]] = None,
        stage: str = "",
        error: str = "",
        started_at: str = "",
        ended_at: str = "",
        url: str = "",
    ) -> None:
        self.wait_records.append(
            {
                "name": name,
                "duration_ms": duration_ms,
                "timeout_ms": timeout_ms,
                "result": result,
                "reason": reason,
                "detail": detail or {},
                "stage": stage or self.stage,
                "error": error,
                "started_at": started_at,
                "ended_at": ended_at,
                "url": url,
            }
        )

    def add_field_action(self, action: str, label: str, value: Any, control_type: str, result: str) -> None:
        self.steps.append(
            {
                "type": "field",
                "action": action,
                "label": label,
                "value": value,
                "control_type": control_type,
                "result": result,
            }
        )

    def add_table_snapshot(self, columns: List[str], rows_preview: List[Dict[str, Any]]) -> None:
        self.tables.append({"columns": columns, "rows_preview": rows_preview})

    def add_dialog_action(self, title: str, action: str, detail: Dict[str, Any]) -> None:
        self.dialogs.append({"title": title, "action": action, "detail": detail})

    def add_notification(self, title: str, message: str, level: str) -> None:
        self.notifications.append({"title": title, "message": message, "level": level})

    def add_mutation_record(self, record: Dict[str, Any]) -> None:
        if record:
            self.mutation_records.append(record)

    def add_unique_hint(self, hint: str) -> None:
        hint = (hint or "").strip()
        if hint:
            self.unique_hints.append(hint)

    def add_artifact(
        self,
        path: Union[str, Path],
        kind: str = "artifact",
        *,
        label: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        normalized_path = _normalize_path(path)
        artifact = {
            "path": normalized_path,
            "kind": kind,
            "label": label or "",
            "meta": meta or {},
        }
        self.artifacts.append(artifact)

    def set_html_builder(self, builder: Callable[["ReportContext"], str]) -> None:
        self._html_builder = builder

    def finalize(self) -> None:
        if not self.ended_at:
            self.ended_at = _now_ts()
        if not self.page_url:
            self.page_url = ""
        if not self.final_status:
            if self.result:
                self.final_status = self.result.get("final_status", "")
            elif self.errors:
                self.final_status = "FAILED"
            else:
                self.final_status = "PASSED"
        if self.wait_records:
            try:
                self.add_step("wait.summary", {"top3_by_stage": self.summarize_waits()})
            except Exception:
                pass

    # ---------------- 导出 ----------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "work_id": self.work_id,
            "test_id": self.test_id,
            "nodeid": self.nodeid,
            "display_name": self.display_name,
            "test_title": self.test_title or self.display_name,
            "menu_path": self.menu_path,
            "query_path": self.query_path,
            "page_url": self.page_url,
            "action": self.action,
            "actions": self.actions,
            "final_status": self.final_status,
            "result": self.result,
            "capabilities": self.capabilities,
            "generated_data": self.generated_data,
            "fields": self.fields,
            "stage": self.stage,
            "stage_records": self.stage_records,
            "steps": self.steps,
            "tables": self.tables,
            "dialogs": self.dialogs,
            "notifications": self.notifications,
            "wait_records": self.wait_records,
            "mutation_records": self.mutation_records,
            "unique_hints": self.unique_hints,
            "soft_fails": self.soft_fails,
            "warnings": self.warnings,
            "errors": self.errors,
            "artifacts_dir": str(self.artifacts_dir),
            "artifacts": self.artifacts,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
        }

    def write_context(self) -> Path:
        self.ensure_artifacts_dir()
        path = self.artifacts_dir / "context.json"
        write_json(path, self.to_dict())
        return path

    # ---------------- artifacts naming ----------------
    def artifact_filename(
        self,
        label: str,
        *,
        action: Optional[str] = None,
        ext: str = "png",
        timestamp: Optional[str] = None,
    ) -> Path:
        try:
            self._refresh_artifacts_dir()
        except Exception:
            # 命名逻辑不能影响主流程
            pass
        display = self.display_name or self.test_title or self.test_id or "用例"
        action_text = action or self.action or "ACTION"
        label_text = label or "artifact"
        ts = timestamp or datetime.now().strftime("%Y%m%d_%H%M%S")
        raw_name = f"{display}__{action_text}__{label_text}__{ts}"
        safe_name = sanitize_filename(raw_name, max_len=120)
        suffix = ext.lstrip(".") or "dat"
        return self.artifacts_dir / f"{safe_name}.{suffix}"

    # ---------------- summaries ----------------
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

    def summarize_artifacts(self) -> str:
        names: List[str] = []
        for artifact in self.artifacts:
            path = artifact.get("path", "")
            if not path:
                continue
            base = Path(str(path)).name
            names.append(decode_u_escapes(base))
        return ", ".join(names[:6])

    def summarize_stages(self) -> str:
        parts = []
        for record in self.stage_records[:6]:
            parts.append(f"{record.get('stage_name')}:{record.get('status')}")
        return ", ".join(parts)

    def summarize_waits(self, top_n: int = 3) -> Dict[str, List[Dict[str, Any]]]:
        summary: Dict[str, List[Dict[str, Any]]] = {}
        for record in self.wait_records:
            stage = record.get("stage") or "unknown"
            summary.setdefault(stage, []).append(record)

        trimmed: Dict[str, List[Dict[str, Any]]] = {}
        for stage, records in summary.items():
            sorted_records = sorted(records, key=lambda item: int(item.get("duration_ms", 0)), reverse=True)
            trimmed[stage] = [
                {
                    "name": item.get("name"),
                    "duration_ms": item.get("duration_ms"),
                    "timeout_ms": item.get("timeout_ms"),
                    "result": item.get("result"),
                    "reason": item.get("reason"),
                }
                for item in sorted_records[:top_n]
            ]
        return trimmed

    def to_user_properties(self) -> List[tuple[str, str]]:
        return [
            ("DISPLAY_NAME", self.display_name),
            ("PATH", self.menu_path),
            ("QUERY", self.query_path),
            ("ACTION", self.action or ", ".join(self.actions[:1])),
            ("ARTIFACTS", self.summarize_artifacts()),
            ("DATA", self.summarize_data()),
            ("FIELDS", self.summarize_fields()),
            ("STAGES", self.summarize_stages()),
        ]

    # ---------------- HTML details ----------------
    def _details_block(self, title: str, body: str) -> str:
        return f"<details><summary>{html.escape(title)}</summary><pre>{html.escape(body)}</pre></details>"

    def _default_html(self) -> str:
        metadata = {
            "menu_path": self.menu_path,
            "query_path": self.query_path,
            "page_url": self.page_url,
            "action": self.action,
            "final_status": self.final_status,
            "actions": self.actions,
        }
        parts = [
            self._details_block("Metadata", _format_json(metadata)),
            self._details_block("Generated Data", _format_json(self.generated_data)),
            self._details_block("Fields", _format_json(self.fields)),
            self._details_block("Capabilities", _format_json(self.capabilities)),
            self._details_block("Stage Records", _format_json(self.stage_records)),
            self._details_block("Steps", _format_json(self.steps)),
            self._details_block("Tables", _format_json(self.tables)),
            self._details_block("Dialogs", _format_json(self.dialogs)),
            self._details_block("Notifications", _format_json(self.notifications)),
            self._details_block("Wait Records", _format_json(self.wait_records)),
            self._details_block("Mutation Records", _format_json(self.mutation_records)),
            self._details_block("Unique Hints", _format_json(self.unique_hints)),
        ]
        if self.warnings:
            parts.append(self._details_block("Warnings", _format_json(self.warnings)))
        if self.soft_fails:
            parts.append(self._details_block("Soft Fails", _format_json(self.soft_fails)))
        if self.errors:
            parts.append(self._details_block("Errors", _format_json(self.errors)))
        if self.artifacts:
            parts.append(self._details_block("Artifacts", _format_json(self.artifacts)))
        if self.result:
            parts.append(self._details_block("Result", _format_json(self.result)))
        return "".join(parts)

    def to_html_details(self) -> str:
        if self._html_builder:
            try:
                return self._html_builder(self)
            except Exception:
                # 回退默认渲染，避免影响主流程
                return self._default_html()
        return self._default_html()

    # ---------------- internal helpers ----------------
    def _dir_name_candidate(self) -> str:
        if self.display_name:
            base = f"{self.display_name}__{self.action or 'ACTION'}"
        else:
            base = self.test_id or self.nodeid
        return sanitize_filename(base, max_len=120)

    def _refresh_artifacts_dir(self) -> None:
        if not self._base_results_dir:
            self._base_results_dir = settings.RESULTS_DIR / self.work_id
        new_dir = self._base_results_dir / self._dir_name_candidate()
        if not self.artifacts_dir:
            self.artifacts_dir = new_dir
            return
        if new_dir == self.artifacts_dir:
            return

        old_dir = self.artifacts_dir
        try:
            if old_dir.exists() and not new_dir.exists():
                shutil.move(str(old_dir), str(new_dir))
            self.artifacts_dir = new_dir
        except Exception as exc:
            # 目录调整失败不能影响主流程，保留旧目录并记录 warning
            self.add_warning({"message": "artifacts_dir refresh failed", "context": {"from": str(old_dir), "to": str(new_dir), "error": str(exc)}})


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
    test_id = sanitize_filename(item.nodeid, max_len=120)
    artifacts_dir = settings.RESULTS_DIR / work_id / "case"
    ctx = ReportContext(
        work_id=work_id,
        test_id=test_id,
        nodeid=item.nodeid,
        artifacts_dir=artifacts_dir,
    )
    setattr(item, "_report_context", ctx)
    return ctx
