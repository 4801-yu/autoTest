# config/test_config.py
from __future__ import annotations

from pathlib import Path
from config.settings import settings


class TestConfig:
    ENABLE_ROW_DELETE = False
    # 兼容 BaseTest.wait_for_loading 读取
    TEST_CONFIG = {
        "wait_timeout": 5000,
        "timeout": settings.BROWSER_CONFIG.get("timeout", 30000),
    }

    EXECUTION = {
        "max_workers": 4,
        "test_timeout": 300,
        "retry_failed": 1,
        "shuffle_tests": False,
    }

    REPORT = {
        "html_report": True,
        "json_report": True,
        "junit_report": False,
        "allure_report": False,
        "report_title": "自动化测试报告",
        "report_theme": "standard",
    }

    SCREENSHOT = {
        "on_failure": True,
        "on_success": False,
        "on_skip": False,
        "full_page": True,
        "quality": 85,
    }

    ASSERT = {
        "soft_assert": False,
        "assert_timeout": 5000,
        "ignore_errors": [],
    }

    CRUD_TEST = {
        "enable_create": True,
        "enable_read": True,
        "enable_update": True,
        "enable_delete": True,
        "create_retry": 2,
        "delete_confirm": True,
        "data_verification": True,
    }

    # 等待/轮询默认预算（毫秒）
    WAIT = {
        "fast_timeout_ms": 1500,
        "short_timeout_ms": 12000,
        "submit_budget_ms": 10000,
        "delete_budget_ms": 15000,
        "verification_budget_ms": 20000,
        "capability_budget_ms": 5000,
        "page_ready_timeout_ms": 12000,
        "table_ready_timeout_ms": 12000,
        "dialog_ready_timeout_ms": 10000,
        "dialog_gone_timeout_ms": 8000,
        "loading_gone_timeout_ms": 8000,
        "refresh_timeout_ms": 12000,
        "notification_timeout_ms": 5000,
        "find_row_timeout_ms": 8000,
        "find_row_limit": 20,
        "find_row_poll_interval_ms": 250,
        "verification_item_timeout_ms": 6000,
        "delete_verify_timeout_ms": 12000,
        "query_timeout_ms": 10000,
        "query_reset_timeout_ms": 8000,
    }

    # 等待/轮询默认预算（毫秒）
    WAIT = {
        "fast_timeout_ms": 1500,
        "short_timeout_ms": 12000,
        "submit_budget_ms": 10000,
        "delete_budget_ms": 15000,
        "verification_budget_ms": 20000,
        "capability_budget_ms": 5000,
        "page_ready_timeout_ms": 12000,
        "table_ready_timeout_ms": 12000,
        "dialog_ready_timeout_ms": 10000,
        "dialog_gone_timeout_ms": 10000,
        "loading_gone_timeout_ms": 10000,
        "refresh_timeout_ms": 12000,
        "notification_timeout_ms": 5000,
        "find_row_timeout_ms": 8000,
        "find_row_limit": 20,
        "find_row_poll_interval_ms": 250,
        "verification_item_timeout_ms": 6000,
        "delete_verify_timeout_ms": 12000,
        "query_timeout_ms": 10000,
        "query_reset_timeout_ms": 8000,
    }

    # 兼容 BaseTest._save_crud_result
    _PATH_MAP = {
        "reports": settings.RESULTS_DIR,  # 结果 JSON
        "logs": settings.LOGS_DIR,
        "screenshots": settings.SCREENSHOTS_DIR,
        "exports": settings.EXPORTS_DIR,
    }

    def get_path(self, key: str) -> Path:
        if key not in self._PATH_MAP:
            raise KeyError(f"未知路径 key={key}, 支持: {list(self._PATH_MAP.keys())}")
        return self._PATH_MAP[key]


test_config = TestConfig()
