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
import html
import json

from config.settings import settings
from utils.helpers import UIAutomationError, write_json
from utils.paths import sanitize_filename
from tests.smoke.reporting.report_builder import ReportBuilder


def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _format_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _unique_extend(target: List[Any], values: List[Any]) -> None:
    def _key(value: Any) -> str:
        if isinstance(value, dict):
            return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        return str(value)

    seen = {_key(item) for item in target}
    for value in values:
        key = _key(value)
        if key in seen:
            continue
        target.append(value)
        seen.add(key)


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
    actions: List[str] = field(default_factory=list)
    action: str = ""
    action_status: str = ""
    final_status: str = ""
    capabilities: Dict[str, Any] = field(default_factory=dict)
    generated_data: Dict[str, Any] = field(default_factory=dict)
    fields: Dict[str, List[Any]] = field(default_factory=lambda: {"form": [], "table": [], "query": []})
    stage_data: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    stage_records: List[Dict[str, Any]] = field(default_factory=list)
    current_stage: str = ""
    steps: List[Dict[str, Any]] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    dialogs: List[Dict[str, Any]] = field(default_factory=list)
    notifications: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    soft_fails: List[str] = field(default_factory=list)
    artifacts_dir: Path = field(default_factory=Path)
    artifacts: List[str] = field(default_factory=list)
    artifact_records: List[Dict[str, Any]] = field(default_factory=list)
    started_at: str = field(default_factory=_now_ts)
    ended_at: str = ""

    def ensure_artifacts_dir(self) -> None:
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    def set_paths(self, menu_path: str, query_path: Optional[str] = None) -> None:
        self.menu_path = menu_path or ""
        if query_path is not None:
            self.query_path = query_path

    def set_page_url(self, url: str) -> None:
        self.page_url = url or ""

    def set_display_name(self, display_name: str) -> None:
        self.display_name = display_name or ""
        self.test_title = self.display_name

    def set_actions(self, actions: List[str]) -> None:
        self.actions = list(dict.fromkeys(actions))

    def add_action(self, action: str) -> None:
        if action and action not in self.actions:
            self.actions.append(action)

    def set_action(self, action: str, *, status: Optional[str] = None) -> None:
        if not action:
            return
        self.action = action
        self.add_action(action)
        if status:
            self.action_status = status

    def set_final_status(self, status: str) -> None:
        self.final_status = status or ""

    def set_stage(self, stage_name: str, *, description: str = "") -> None:
        self.current_stage = stage_name or ""
        if stage_name:
            payload = {"stage": stage_name}
            if description:
                payload["description"] = description
            self.add_step("stage.started", payload)

    def add_stage_record(
        self,
        *,
        stage_name: str,
        status: str,
        summary: str,
        error: Optional[Dict[str, Any]] = None,
        duration_ms: int = 0,
    ) -> None:
        record = {
            "stage_name": stage_name,
            "status": status,
            "summary": summary,
            "duration_ms": int(duration_ms or 0),
            "error": error or {},
        }
        self.stage_records.append(record)
        self.add_step("stage.ended", record)

    def add_stage_data(self, stage_name: str, data: Dict[str, Any]) -> None:
        if not stage_name:
            stage_name = self.current_stage or "unknown"
        self.stage_data.setdefault(stage_name, [])
        self.stage_data[stage_name].append(data)

    def set_capabilities(self, capabilities: Dict[str, Any]) -> None:
        self.capabilities = dict(capabilities)

    def add_data(self, data: Dict[str, Any]) -> None:
        if not data:
            return
        self.generated_data.update(data)

    def add_fields(self, category: str, values: List[Any]) -> None:
        if not values:
            return
        if category not in self.fields:
            self.fields[category] = []
        _unique_extend(self.fields[category], list(values))

    def add_soft_fail(self, message: str) -> None:
        if message:
            self.soft_fails.append(message)

    def add_warning(self, message: str, *, context: Optional[Dict[str, Any]] = None) -> None:
        if not message:
            return
        self.warnings.append({"message": message, "context": context or {}})

    def add_error(self, error: Union[str, Exception, UIAutomationError, Dict[str, Any]]) -> None:
        """
        记录错误信息（统一异常出口）。

        Args:
            error: UIAutomationError、Exception、dict 或字符串。

        说明:
            - UIAutomationError 会保留 code/context/url 等诊断字段。
            - dict 会直接落地。
            - 普通异常则记录 message 字符串。
        """
        if isinstance(error, dict):
            self.errors.append(error)
        elif isinstance(error, UIAutomationError):
            self.errors.append(
                {
                    "message": error.message,
                    "code": error.code,
                    "context": error.context,
                    "url": error.url,
                    "screenshot_path": error.screenshot_path,
                }
            )
        elif error:
            self.errors.append({"message": str(error)})

    def add_step(self, name: str, data: Dict[str, Any]) -> None:
        """
        记录步骤信息。

        Args:
            name: 步骤名称。
            data: 诊断数据（键值对）。
        """
        self.steps.append({"name": name, "data": data})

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
        """
        记录表格快照。

        Args:
            columns: 列名列表。
            rows_preview: 预览行数据（通常取前 3 行）。
        """
        self.tables.append({"columns": columns, "rows_preview": rows_preview})

    def add_dialog_action(self, title: str, action: str, detail: Dict[str, Any]) -> None:
        """
        记录弹窗操作。

        Args:
            title: 弹窗标题。
            action: 动作名。
            detail: 详细信息。
        """
        self.dialogs.append({"title": title, "action": action, "detail": detail})

    def add_notification(self, title: str, message: str, level: str) -> None:
        """
        记录通知信息。

        Args:
            title: 通知标题。
            message: 通知内容。
            level: 通知级别（info/warn/error）。
        """
        self.notifications.append({"title": title, "message": message, "level": level})

    def _relative_artifact(self, path: Path | str) -> str:
        raw = Path(path)
        try:
            relative = raw.relative_to(settings.RESULTS_DIR)
            return relative.as_posix()
        except ValueError:
            return str(raw)

    def add_artifact(self, path: Path | str) -> None:
        relative = self._relative_artifact(path)
        self.artifacts.append(relative)
        self.artifact_records.append({"path": relative, "kind": "artifact", "label": relative, "meta": {}})

    def add_artifact_record(
        self,
        *,
        path: Path | str,
        kind: str,
        label: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        relative = self._relative_artifact(path)
        record = {
            "path": relative,
            "kind": kind,
            "label": label or kind,
            "meta": meta or {},
        }
        self.artifact_records.append(record)
        if relative not in self.artifacts:
            self.artifacts.append(relative)

    def finalize(self) -> None:
        if not self.ended_at:
            self.ended_at = _now_ts()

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
            "actions": self.actions,
            "action": self.action,
            "action_status": self.action_status,
            "final_status": self.final_status,
            "capabilities": self.capabilities,
            "generated_data": self.generated_data,
            "fields": self.fields,
            "stage_data": self.stage_data,
            "stage_records": self.stage_records,
            "steps": self.steps,
            "tables": self.tables,
            "dialogs": self.dialogs,
            "notifications": self.notifications,
            "warnings": self.warnings,
            "soft_fails": self.soft_fails,
            "errors": self.errors,
            "artifacts_dir": str(self.artifacts_dir),
            "artifacts": self.artifacts,
            "artifact_records": self.artifact_records,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
        }

    def write_context(self) -> Path:
        self.ensure_artifacts_dir()
        path = self.artifacts_dir / "context.json"
        write_json(path, self.to_dict())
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

    def summarize_stages(self) -> str:
        if not self.stage_records:
            return ""
        passed = sum(1 for r in self.stage_records if str(r.get("status", "")).upper() in {"PASS", "PASSED"})
        failed = sum(1 for r in self.stage_records if str(r.get("status", "")).upper() in {"FAIL", "FAILED"})
        return f"pass={passed}, fail={failed}"

    def summary_artifacts(self) -> str:
        return ", ".join(self.artifacts)

    def to_user_properties(self) -> List[tuple[str, str]]:
        return [
            ("DISPLAY_NAME", self.display_name),
            ("PATH", self.menu_path),
            ("QUERY", self.query_path),
            ("ACTION", self.action or ", ".join(self.actions)),
            ("ARTIFACTS", self.summary_artifacts()),
            ("DATA", self.summarize_data()),
            ("FIELDS", self.summarize_fields()),
            ("STAGES", self.summarize_stages()),
        ]

    def _details_block(self, title: str, body: str) -> str:
        return f"<details><summary>{html.escape(title)}</summary><pre>{html.escape(body)}</pre></details>"

    def to_html_details(self) -> str:
        return ReportBuilder().build_details(self)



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
