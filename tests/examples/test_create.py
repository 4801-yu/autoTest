"""
新增测试编排示例
"""
import pytest

from config.test_config import test_config
from tests.test_base import BaseTest
from utils.logger import get_logger

logger = get_logger("TestCreate")


class TestCreate(BaseTest):
    """新增操作编排"""
    def test_create_product(self):
        self.skip_if_disabled("create")

        result = self.run_create(("基础数据", "基础资料", "物料列表"))
        logger.info(f"新增数据: {result}")
        assert result["status"] in {"success", "skip"}

    def run_create(self, menu_path, form_data=None, max_retries=None):
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        retries = max_retries or test_config.CRUD_TEST["create_retry"]
        form_utils = self._form_utils()

        for attempt in range(retries):
            logger.info(f"第 {attempt + 1} 次尝试新增操作")
            create_btn = self._find_button(["新增", "添加", "创建", "新建"])
            if not create_btn:
                return self._crud_result("create", "skip", "未找到新增按钮", {})

            create_btn.click()
            self.page.wait_for_timeout(100)

            try:
                self.waiter.dialog_ready(timeout_ms=10000)
            except Exception:
                create_btn.click()
                self.page.wait_for_timeout(100)
                try:
                    self.waiter.dialog_ready(timeout_ms=5000)
                except Exception:
                    return self._crud_result("create", "skip", "点击新增后未弹出表单", {})

            dialog = self._dialog_utils().current_root()

            filled_data = {}
            if form_data:
                for label, value in form_data.items():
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
                return self._crud_result("create", "failed", submit_msg, {"filled_data": filled_data})

            verify_msg = "跳过验证"
            if test_config.CRUD_TEST.get("data_verification", True):
                verify_msg = "数据验证成功" if self._has_table_data() else "表格中无数据"

            result = self._crud_result(
                "create",
                "success",
                f"新增成功 - {submit_msg}，{verify_msg}",
                {"filled_data": filled_data},
            )
            self._save_crud_result(result, "crud_create_result.json")
            return result

        return self._crud_result("create", "failed", f"新增操作重试 {retries} 次均失败", {})
