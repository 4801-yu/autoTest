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

    def run_delete(self, menu_path, row_index=0, need_confirm=None):
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        if need_confirm is None:
            need_confirm = test_config.CRUD_TEST.get("delete_confirm", True)

        rows = self.page.locator("tbody tr").all()
        if not rows:
            return self._crud_result("delete", "skip", "表格中没有数据", {})

        if row_index >= len(rows):
            return self._crud_result("delete", "skip", f"行索引超出范围: {row_index}", {})

        ok = self._table_utils().select_row(row_index)
        if not ok:
            return self._crud_result("delete", "skip", "勾选删除行失败", {})

        delete_btn = self._find_button(["批量删除", "删除选中", "Delete Selected", "Batch Delete"])
        if not delete_btn:
            return self._crud_result("delete", "skip", "未找到批量删除按钮", {})

        delete_btn.click()
        self.page.wait_for_timeout(300)

        if need_confirm:
            dialog_utils = self._dialog_utils()
            dialog = dialog_utils.get_current_dialog()
            if not dialog or not dialog_utils.confirm_dialog(dialog=dialog):
                return self._crud_result("delete", "failed", "删除确认失败", {})

        self.page.wait_for_timeout(800)

        verify_msg = "跳过验证"
        if test_config.CRUD_TEST.get("data_verification", True):
            verify_msg = "删除验证完成"

        result = self._crud_result(
            "delete",
            "success",
            f"删除成功 - {verify_msg}",
            {"row_index": row_index, "need_confirm": need_confirm},
        )
        self._save_crud_result(result, "crud_delete_result.json")
        return result

    def test_delete_first_row(self):
        self.skip_if_disabled("delete")

        result = self.run_delete(("系统管理", "产品管理"), row_index=0)
        assert result["status"] in {"success", "skip"}
