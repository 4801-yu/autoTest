from __future__ import annotations

import pytest

from tests.test_base import BaseTest
from config.settings import settings
from flows.smoke_flow import SmokeFlow, SmokePageResult
from utils.data.permission import PageSpec
from utils.data import data_registry
from utils.helpers import write_json
from utils.paths import sanitize_filename
from utils.logger import get_logger

logger = get_logger("SmokeMainPaths")


def _normalize_action(action: str) -> str:
    mapping = {
        "查询": "QUERY",
        "新增": "CREATE",
        "编辑": "UPDATE",
        "删除": "DELETE",
        "导入": "IMPORT",
        "导出": "EXPORT",
    }
    return mapping.get(action, action.upper())


def _expand_cases() -> list:
    cases: list = []
    specs = data_registry.permission.pages()
    leaf_counts: dict[str, int] = {}
    for spec in specs:
        leaf = spec.menu_path[-1] if spec.menu_path else ""
        leaf_counts[leaf] = leaf_counts.get(leaf, 0) + 1
    for spec in specs:
        leaf = spec.menu_path[-1] if spec.menu_path else ""
        prefix = leaf
        if leaf_counts.get(leaf, 0) > 1 and len(spec.menu_path) > 1:
            prefix = f"{spec.menu_path[-2]} > {leaf}"
        for action in spec.actions:
            normalized = _normalize_action(action)
            case_id = f"{prefix}::{normalized}"
            cases.append(pytest.param(spec, normalized, id=case_id))
    return cases


class TestSmokeCrud(BaseTest):
    """
    全站健康检查（快速反馈）：
    - permission-tree 全页面
    - CRUDQ 正常流（按权限声明；UI 找不到入口记 soft-fail，不中断全局）
    """
    LOGIN_REQUIRED = False

    @pytest.mark.parametrize("spec, action", _expand_cases())
    def test_smoke_page(self, spec: PageSpec, action: str, report_ctx):
        display_name = " > ".join(spec.menu_path)
        report_ctx.set_display_name(display_name)
        report_ctx.set_paths(display_name, spec.query_path)
        report_ctx.set_action(action)

        flow = SmokeFlow(self)
        result: SmokePageResult = flow.run_action(spec, action, soft_fail=True)
        report_ctx.set_capabilities(result.capabilities)
        report_ctx.add_data(result.generated_data)
        report_ctx.add_fields("form", result.fields.get("form", []))
        report_ctx.add_fields("query", result.fields.get("query", []))
        report_ctx.add_fields("table", result.fields.get("table", []))
        report_ctx.set_checks({"query_check": result.query_check})
        for action in result.executed:
            report_ctx.add_executed_action(action)
        if result.stage_records:
            report_ctx.stage_records = list(result.stage_records)

        # 落盘（便于排查）
        out_dir = settings.RESULTS_DIR / "smoke"
        out_dir.mkdir(parents=True, exist_ok=True)
        safe_name = sanitize_filename(spec.full_menu or spec.menu_path[-1])
        file = out_dir / f"{safe_name}_{action.lower()}_smoke_action.json"
        write_json(file, result.__dict__)
        report_ctx.add_artifact(file, name="smoke_action", kind="json", stage="DONE")

        # 规则：硬错误直接 fail；soft-fail 只记录不 fail
        if result.errors:
            if result.result_summary:
                report_ctx.set_result(
                    status=result.result_summary.get("status", "FAILED"),
                    stage=result.result_summary.get("stage", report_ctx._last_stage()),
                    reason_code=result.result_summary.get("reason_code", "UNEXPECTED_EXCEPTION"),
                    message=result.result_summary.get("message", "")[:120],
                    checks=result.result_summary.get("checks", {}),
                    repro=result.result_summary.get("repro", {}),
                )
            for err in result.errors:
                report_ctx.add_error(err)
            pytest.fail(f"{result.page} 执行失败: {result.errors} | soft={result.soft_fails}")

        # 你也可以选择：soft-fail 计入 pytest 警告（不失败）
        if result.soft_fails:
            for sf in result.soft_fails:
                report_ctx.add_soft_fail(sf)
            logger.warning(f"{result.page} soft-fail: {result.soft_fails}")

        try:
            table = self.page.locator(".vxe-table, .el-table, table").first
            if table.count() > 0 and table.is_visible():
                columns = self.table_utils.get_headers()
                report_ctx.add_fields("table", [col.name for col in columns])
        except Exception:
            pass
