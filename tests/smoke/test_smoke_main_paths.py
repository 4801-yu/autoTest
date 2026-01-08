# tests/smoke/test_smoke_main_paths.py
from __future__ import annotations

import json
from pathlib import Path
from typing import List

import pytest

from tests.test_base import BaseTest
from config.settings import settings
from flows.smoke_flow import SmokeFlow, SmokePageResult
from utils.data.permission_loader import PageSpec
from utils.logger import get_logger

logger = get_logger("SmokeMainPaths")

PERM_TREE_FILE = settings.RESOURCES_DIR / "trees" / "permission-tree.json"


def _ids(spec: PageActionSpec) -> str:
    return " > ".join(spec.menu_path)


class TestSmokeMainPaths(BaseTest):
    """
    全站健康检查（快速反馈）：
    - permission-tree 全页面
    - CRUDQ 正常流（按权限声明；UI 找不到入口记 soft-fail，不中断全局）
    """
    LOGIN_REQUIRED = False

    @pytest.mark.parametrize("spec", build_page_specs(PERM_TREE_FILE), ids=_ids)
    def test_smoke_page(self, spec: PageSpec):
        flow = SmokeFlow(self)
        result: SmokePageResult = flow.run_page(spec, soft_fail=True)

        # 落盘（便于排查）
        out_dir = settings.RESULTS_DIR / "smoke"
        out_dir.mkdir(parents=True, exist_ok=True)
        file = out_dir / f"{spec.menu_path[-1]}_smoke.json"
        file.write_text(json.dumps(result.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")

        # 规则：硬错误直接 fail；soft-fail 只记录不 fail
        if result.errors:
            pytest.fail(f"{result.page} 执行失败: {result.errors} | soft={result.soft_fails}")

        # 你也可以选择：soft-fail 计入 pytest 警告（不失败）
        if result.soft_fails:
            logger.warning(f"{result.page} soft-fail: {result.soft_fails}")
