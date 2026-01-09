# tests/smoke/test_smoke_main_paths.py
from __future__ import annotations

import json

import pytest

from tests.test_base import BaseTest
from config.settings import settings
from flows.smoke_flow import SmokeFlow, SmokePageResult
from utils.data.permission_loader import PageSpec, PermissionLoader
from utils.paths import sanitize_filename
from utils.logger import get_logger
from utils.reports.html_reporter import set_test_context

logger = get_logger("SmokeMainPaths")

def _ids(spec: PageSpec) -> str:
    return " > ".join(spec.menu_path)


def _load_specs() -> list[PageSpec]:
    loader = PermissionLoader()
    return loader.collect_page_specs()


class TestSmokeMainPaths(BaseTest):
    """
    全站健康检查（快速反馈）：
    - permission-tree 全页面
    - CRUDQ 正常流（按权限声明；UI 找不到入口记 soft-fail，不中断全局）
    """
    LOGIN_REQUIRED = False

    @pytest.mark.parametrize("spec", _load_specs(), ids=_ids)
    def test_smoke_page(self, spec: PageSpec, request):
        flow = SmokeFlow(self)
        result: SmokePageResult = flow.run_page(spec, soft_fail=True)

        # 落盘（便于排查）
        out_dir = settings.RESULTS_DIR / "smoke"
        out_dir.mkdir(parents=True, exist_ok=True)
        safe_name = sanitize_filename(spec.full_menu or spec.menu_path[-1])
        file = out_dir / f"{safe_name}_smoke.json"
        file.write_text(json.dumps(result.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")

        # 规则：硬错误直接 fail；soft-fail 只记录不 fail
        work_id = spec.query_path or spec.full_menu
        payload = {
            "work_id": work_id,
            "summary": {
                "executed": result.executed,
                "assertions": ["smoke flow completed"],
                "soft_fails": result.soft_fails,
                "errors": result.errors,
            },
            "generated_data": {},
            "page_fields": {
                "form_fields": [],
                "query_fields": [],
                "table_columns": [],
            },
        }
        set_test_context(request.node, work_id, payload)

        if result.errors:
            pytest.fail(f"{result.page} 执行失败: {result.errors} | soft={result.soft_fails}")

        # 你也可以选择：soft-fail 计入 pytest 警告（不失败）
        if result.soft_fails:
            logger.warning(f"{result.page} soft-fail: {result.soft_fails}")
