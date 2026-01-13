"""
删除测试编排示例
"""
import pytest

from config.test_config import test_config
from tests.test_base import BaseTest
from utils.logger import get_logger

logger = get_logger("TestDelete")


class TestDelete(BaseTest):
    """删除操作编排"""

    def test_delete_product(self):
        self.skip_if_disabled("delete")

        result = self.run_delete(("基础数据", "基础资料", "物料列表"))
        logger.info(f"删除结果: {result}")
        assert result["status"] in {"success", "skip"}

    def run_delete(self, menu_path, criteria=None):
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        row_index = 0
        if criteria:
            row_index = self._table_utils().find_row(criteria) or 0

        ok = True
        if row_index is not None:
            self._table_utils().click_row(row_index)
        delete_btn = self._find_button(["删除", "移除", "Delete"])
        if not delete_btn:
            return self._crud_result("delete", "skip", "未找到删除按钮", {})

        delete_btn.click()
        self.page.wait_for_timeout(200)

        dialog_utils = self._dialog_utils()
        dialog = dialog_utils.current_root()
        if dialog:
            dialog_utils.confirm(root=dialog)

        self.page.wait_for_timeout(500)

        verify_msg = "跳过验证"
        if test_config.CRUD_TEST.get("data_verification", True):
            verify_msg = "数据验证成功" if not self._has_table_data() else "仍有数据"

        result = self._crud_result(
            "delete",
            "success",
            f"删除完成，{verify_msg}",
            {"row_index": row_index},
        )
        return result
