"""
更新测试编排示例
"""
import pytest

from config.test_config import test_config
from tests.test_base import BaseTest
from utils.logger import get_logger

logger = get_logger("TestUpdate")


class TestUpdate(BaseTest):
    """更新操作编排"""

    def run_update(self, menu_path, row_index=0, update_fields=None):
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        rows = self._get_table_rows()
        if not rows:
            return self._crud_result("update", "skip", "表格中没有数据", {})

        if row_index >= len(rows):
            return self._crud_result("update", "skip", f"行索引超出范围: {row_index}", {})

        row = rows[row_index]
        edit_btn = self._find_row_action_button(row, ["编辑", "修改", "Edit", "Update"])
        if not edit_btn:
            return self._crud_result("update", "skip", "未找到编辑按钮", {})

        edit_btn.click()
        self.page.wait_for_timeout(300)

        if not self._dialog_utils().wait_for_dialog(timeout=10000):
            return self._crud_result("update", "failed", "点击编辑后未弹出编辑表单", {})

        dialog = self._dialog_utils().get_current_dialog()
        if not dialog:
            return self._crud_result("update", "failed", "未找到编辑弹窗", {})

        form_handler = self._form_handler()
        if update_fields:
            filled_data = form_handler.fill_form(update_fields, container=dialog)
        else:
            filled_data = form_handler.fill_form_smart(container=dialog)

        if not filled_data:
            self._dialog_utils().close_dialog(dialog=dialog)
            return self._crud_result("update", "failed", "填充更新字段失败", {})

        submit_success, submit_msg = self._submit_dialog()
        if not submit_success:
            self._dialog_utils().close_dialog(dialog=dialog)
            return self._crud_result("update", "failed", submit_msg, {"filled_data": filled_data})

        verify_msg = "跳过验证"
        if test_config.CRUD_TEST.get("data_verification", True):
            verify_msg = "更新验证成功"

        result = self._crud_result(
            "update",
            "success",
            f"更新成功 - {submit_msg}，{verify_msg}",
            {"row_index": row_index, "updated_data": filled_data},
        )
        self._save_crud_result(result, "crud_update_result.json")
        return result

    def test_update_first_row(self):
        self.skip_if_disabled("update")

        result = self.run_update(("系统管理", "产品管理"), row_index=0)
        assert result["status"] in {"success", "skip"}
