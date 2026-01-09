from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import html
import json

from config.settings import settings
from utils.helpers import write_json
from utils.paths import sanitize_filename


def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _format_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


@dataclass
class ReportContext:
    work_id: str
    test_id: str
    nodeid: str
    display_name: str = ""
    test_title: str = ""
    menu_path: str = ""
    query_path: str = ""
    actions: List[str] = field(default_factory=list)
    capabilities: Dict[str, bool] = field(default_factory=dict)
    generated_data: Dict[str, Any] = field(default_factory=dict)
    fields: Dict[str, List[str]] = field(default_factory=lambda: {"form": [], "table": [], "query": []})
    soft_fails: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    artifacts_dir: Path = field(default_factory=Path)
    artifacts: List[str] = field(default_factory=list)
    started_at: str = field(default_factory=_now_ts)
    ended_at: str = ""

    def ensure_artifacts_dir(self) -> None:
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    def set_paths(self, menu_path: str, query_path: Optional[str] = None) -> None:
        self.menu_path = menu_path or ""
        if query_path is not None:
            self.query_path = query_path

    def set_display_name(self, display_name: str) -> None:
        self.display_name = display_name or ""
        self.test_title = self.display_name

    def set_actions(self, actions: List[str]) -> None:
        self.actions = list(dict.fromkeys(actions))

    def add_action(self, action: str) -> None:
        if action and action not in self.actions:
            self.actions.append(action)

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
        if message:
            self.soft_fails.append(message)

    def add_error(self, message: str) -> None:
        if message:
            self.errors.append(message)

    def add_artifact(self, path: Path) -> None:
        try:
            relative = path.relative_to(settings.RESULTS_DIR)
            self.artifacts.append(relative.as_posix())
        except ValueError:
            self.artifacts.append(str(path))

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
            "actions": self.actions,
            "capabilities": self.capabilities,
            "generated_data": self.generated_data,
            "fields": self.fields,
            "soft_fails": self.soft_fails,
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
        return ", ".join(self.artifacts)

    def to_user_properties(self) -> List[tuple[str, str]]:
        return [
            ("DISPLAY_NAME", self.display_name),
            ("PATH", self.menu_path),
            ("QUERY", self.query_path),
            ("ACTIONS", ", ".join(self.actions)),
            ("ARTIFACTS", self.summary_artifacts()),
            ("DATA", self.summarize_data()),
            ("FIELDS", self.summarize_fields()),
        ]

    def _details_block(self, title: str, body: str) -> str:
        return f"<details><summary>{html.escape(title)}</summary><pre>{html.escape(body)}</pre></details>"

    def to_html_details(self) -> str:
        metadata = {
            "menu_path": self.menu_path,
            "query_path": self.query_path,
            "actions": self.actions,
            "generated_data": self.generated_data,
        }
        parts = [
            self._details_block("Metadata", _format_json(metadata)),
            self._details_block("Generated Data", _format_json(self.generated_data)),
            self._details_block("Page Fields", _format_json(self.fields)),
            self._details_block("Capability Probe", _format_json(self.capabilities)),
        ]

        if self.soft_fails:
            parts.append(self._details_block("Soft Fails", _format_json(self.soft_fails)))
        if self.errors:
            parts.append(self._details_block("Errors", _format_json(self.errors)))
        if self.artifacts:
            parts.append(self._details_block("Artifacts", _format_json(self.artifacts)))

        return "".join(parts)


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
