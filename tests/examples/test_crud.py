"""
CRUD 编排基类 - 只负责测试流程与结果归档
"""
from typing import Callable, Tuple, Any, Dict

import pytest

from config.test_config import test_config
from tests.test_base import BaseTest
from utils.ui.testing import (
    create_create_tester,
    create_read_tester,
    create_update_tester,
    create_delete_tester,
)
from utils.logger import get_logger

logger = get_logger("CRUDOrchestrator")


class CRUDOrchestrator(BaseTest):
    """CRUD 测试编排器"""

    LOGIN_REQUIRED = True

    def run_operation(
        self,
        menu_path: Tuple[str, ...],
        operation: str,
        tester_factory: Callable[..., Any],
        **kwargs: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        tester = tester_factory(self.page, self.finder)
        result = tester.execute_test(operation, **kwargs)
        tester.save_test_result(result, filename=f"crud_{operation}_result.json")

        if result["status"] in {"failed", "error"}:
            tester.take_screenshot(f"crud_{operation}_failed.png")

        logger.info(f"{operation} 结果: {result['status']} - {result['message']}")
        return result

    def run_create(self, menu_path: Tuple[str, ...]) -> Dict[str, Any]:
        return self.run_operation(menu_path, "create", create_create_tester)

    def run_read(self, menu_path: Tuple[str, ...]) -> Dict[str, Any]:
        return self.run_operation(menu_path, "read", create_read_tester)

    def run_update(self, menu_path: Tuple[str, ...], row_index: int = 0) -> Dict[str, Any]:
        return self.run_operation(
            menu_path,
            "update",
            create_update_tester,
            row_index=row_index,
        )

    def run_delete(self, menu_path: Tuple[str, ...], row_index: int = 0) -> Dict[str, Any]:
        return self.run_operation(
            menu_path,
            "delete",
            create_delete_tester,
            row_index=row_index,
        )

    def skip_if_disabled(self, operation: str):
        if not test_config.CRUD_TEST.get(f"enable_{operation}", True):
            pytest.skip(f"CRUD 配置已禁用 {operation} 操作")
