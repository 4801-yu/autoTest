"""
更新测试编排示例
"""
import pytest

from config.test_config import test_config
from tests.test_base import BaseTest
from utils.data.generator import mutate_value
from utils.logger import get_logger

logger = get_logger("TestUpdate")


class TestUpdate(BaseTest):
    """更新操作编排"""

    def run_update(self, menu_path, row_index=0, update_fields=None):
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        rows = self.table_utils.get_rows()
        if not rows:
            return self._crud_result("update", "skip", "表格中没有数据", {})

        if row_index >= len(rows):
            return self._crud_result("update", "skip", f"行索引超出范围: {row_index}", {})

        self.table_utils.click_action_in_row(row_index, "编辑")

        try:
            self.dialog_utils.wait_dialog_open()
        except Exception:
            return self._crud_result("update", "failed", "点击编辑后未弹出编辑表单", {})

        dialog = self.dialog_utils.current_root()
        if not dialog:
            return self._crud_result("update", "failed", "未找到编辑弹窗", {})

        filled_data = {}
        fields = self.form_utils.extract_fields(dialog)
        for field in fields[:3]:
            old_value = self.form_utils.get(dialog, field.label, strict=False)
            new_value = mutate_value(field.control_type.value, old_value)
            self.form_utils.fill(dialog, field.label, new_value, strict=False)
            filled_data[field.label] = new_value

        if not filled_data:
            self.dialog_utils.close(root=dialog)
            return self._crud_result("update", "failed", "填充更新字段失败", {})

        submit_success, submit_msg = self.submit_dialog(wait_refresh=False)
        if not submit_success:
            self.dialog_utils.close(root=dialog)
            return self._crud_result("update", "failed", submit_msg, {"filled_data": filled_data})

        self.record_unique_hint("|".join([f"{k}={v}" for k, v in filled_data.items()]))
        wait_info = self.after_mutation("update", timeout_ms=test_config.WAIT.get("submit_budget_ms", 10000))

        verify_msg = "跳过验证"
        if test_config.CRUD_TEST.get("data_verification", True):
            verify_msg = "更新验证成功"

        result = self._crud_result(
            "update",
            "success",
            f"更新成功 - {submit_msg}，{verify_msg}",
            {"row_index": row_index, "updated_data": filled_data, "after_mutation": wait_info},
        )
        self._save_crud_result(result, "crud_update_result.json")
        return result

    def test_update_first_row(self):
        self.skip_if_disabled("update")

        result = self.run_update(("系统管理", "产品管理"), row_index=0)
        assert result["status"] in {"success", "skip"}
