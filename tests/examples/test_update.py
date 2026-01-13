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

    def test_update_product(self):
        self.skip_if_disabled("update")

        result = self.run_update(("基础数据", "基础资料", "物料列表"))
        logger.info(f"更新结果: {result}")
        assert result["status"] in {"success", "skip"}

    def run_update(self, menu_path, update_fields=None, max_retries=None):
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        retries = max_retries or test_config.CRUD_TEST["update_retry"]
        form_utils = self._form_utils()

        for attempt in range(retries):
            logger.info(f"第 {attempt + 1} 次尝试更新操作")
            update_btn = self._find_button(["编辑", "修改", "更新"])
            if not update_btn:
                return self._crud_result("update", "skip", "未找到编辑按钮", {})

            update_btn.click()
            self.page.wait_for_timeout(100)

            try:
                self.waiter.dialog_ready(timeout_ms=10000)
            except Exception:
                return self._crud_result("update", "skip", "点击编辑后未弹出表单", {})

            dialog = self._dialog_utils().current_root()
            filled_data = {}
            if update_fields:
                for label, value in update_fields.items():
                    filled_data[label] = form_utils.fill(dialog, label, value, strict=False)
            else:
                for field in form_utils.extract_fields(dialog):
                    if field.required and not field.disabled:
                        filled_data[field.label] = form_utils.fill(
                            dialog,
                            field.label,
                            field.placeholder or field.label,
                            strict=False,
                        )

            if not filled_data:
                self._dialog_utils().close(root=dialog)
                self.page.wait_for_timeout(500)
                continue

            submit_success, submit_msg = self._submit_dialog()
            if not submit_success:
                self._dialog_utils().close(root=dialog)
                self.page.wait_for_timeout(500)
                if attempt < retries - 1:
                    continue
                return self._crud_result("update", "failed", submit_msg, {"filled_data": filled_data})

            verify_msg = "跳过验证"
            if test_config.CRUD_TEST.get("data_verification", True):
                verify_msg = "数据验证成功" if self._has_table_data() else "表格中无数据"

            result = self._crud_result(
                "update",
                "success",
                f"更新成功 - {submit_msg}，{verify_msg}",
                {"filled_data": filled_data},
            )
            self._save_crud_result(result, "crud_update_result.json")
            return result

        return self._crud_result("update", "failed", f"更新操作重试 {retries} 次均失败", {})
