from __future__ import annotations

import pytest

from tests.test_base import BaseTest
from config.settings import settings
from flows.smoke_flow import SmokeFlow, SmokeActionResult
from utils.data.permission import PageSpec
from utils.data import data_registry
from utils.helpers import write_json
from utils.paths import sanitize_filename
from utils.logger import get_logger

logger = get_logger("SmokeMainPaths")


def _load_specs() -> list[PageSpec]:
    return data_registry.permission.pages()


def _case_id(spec: PageSpec, action: str) -> str:
    return f"{'  '.join(spec.menu_path)} [{action}]"


def _load_cases() -> list[pytest.ParameterSet]:
    cases: list[pytest.ParameterSet] = []
    for spec in _load_specs():
        for action in spec.actions:
            cases.append(pytest.param(spec, action, id=_case_id(spec, action)))
    return cases


class TestSmokeCrud(BaseTest):
    """
    全站健康检查（快速反馈）：
    - permission-tree 全页面
    - 单动作维度执行（Summary 行级 ACTION 稳定）
    """
    LOGIN_REQUIRED = False

    @pytest.mark.parametrize("spec,action", _load_cases())
    def test_smoke_page(self, spec: PageSpec, action: str, report_ctx):
        display_name = " > ".join(spec.menu_path)
        report_ctx.set_display_name(display_name)
        report_ctx.set_paths(spec.menu_path, spec.query_path)
        report_ctx.set_actions(spec.actions)
        report_ctx.set_action(action)

        flow = SmokeFlow(self)
        result: SmokeActionResult = flow.run_action(spec, action, soft_fail=True)

        # ReportContext 作为单一真相源：仅使用 flow 产出的结构化数据
        report_ctx.set_capabilities(result.capabilities)
        report_ctx.add_data(result.generated_data)
        for category in ("query", "form", "table"):
            report_ctx.add_fields(category, result.fields.get(category, []))
        report_ctx.set_stage_records(result.stage_records)

        checks = {"query_check": result.query_check} if result.action == "QUERY" else {"crud_check": result.crud_check}
        result_summary = {
            "final_status": result.final_status,
            "action": result.action,
            "message": result.message,
            "repro": {
                "query_path": spec.query_path,
                "url": self.page.url,
                "primary_keys": result.primary_keys,
                "criteria": result.criteria,
            },
            "checks": checks,
        }
        report_ctx.set_result_summary(result_summary)
        report_ctx.set_final_status(result.final_status, url=self.page.url)

        # smoke_action.json（Evidence/Raw Attachments 必备）
        report_ctx.set_stage("result")
        smoke_payload = {
            "page": display_name,
            "action": result.action,
            "action_label": action,
            "final_status": report_ctx.final_status,
            "result_summary": report_ctx.result_summary,
            "stage_records": report_ctx.stage_records,
            "errors": report_ctx.errors,
            "soft_fails": report_ctx.soft_fails,
            "artifacts": report_ctx.artifacts,
        }
        report_ctx.write_smoke_action(smoke_payload)
        report_ctx.set_stage("")

        # 落盘（便于排查）
        out_dir = settings.RESULTS_DIR / "smoke"
        out_dir.mkdir(parents=True, exist_ok=True)
        safe_name = sanitize_filename(spec.full_menu or spec.menu_path[-1])
        safe_action = sanitize_filename(result.action or action or "UNKNOWN")
        file = out_dir / f"{safe_name}_{safe_action}_smoke.json"
        write_json(file, result.__dict__)

        # 规则：硬错误直接 fail；soft-fail 只记录不 fail
        if result.final_status == "FAILED":
            pytest.fail(f"{display_name} [{result.action}] 执行失败: {result.message}")

        if result.final_status == "SOFT_FAIL":
            logger.warning(f"{display_name} [{result.action}] soft-fail: {result.message}")
