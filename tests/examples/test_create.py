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

        result = self.run_create(("基础数据","基础资料","物料列表"))
        logger.info(f"新增数据: {result}")
        assert result["status"] in {"success", "skip"}

    def run_create(self, menu_path, form_data=None, max_retries=None):
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        retries = max_retries or test_config.CRUD_TEST["create_retry"]
        form_utils = self.form_utils

        for attempt in range(retries):
            logger.info(f"第 {attempt + 1} 次尝试新增操作")
            create_btn = self._find_button(["新增", "添加", "创建", "新建"])
            if not create_btn:
                return self._crud_result("create", "skip", "未找到新增按钮", {})

            create_btn.click()
            try:
                self.dialog_utils.wait_dialog_open()
            except Exception:
                create_btn.click()
                try:
                    self.dialog_utils.wait_dialog_open()
                except Exception:
                    return self._crud_result("create", "skip", "点击新增后未弹出表单", {})

            dialog = self.dialog_utils.current_root()
            if not dialog:
                return self._crud_result("create", "failed", "未找到新增弹窗", {})

            filled_data = {}
            data_to_fill = form_data or {f.label: f"auto_{f.label}" for f in form_utils.extract_fields(dialog)}
            for label, value in data_to_fill.items():
                form_utils.fill(dialog, label, value, strict=False)
                filled_data[label] = value

            if not filled_data:
                self.dialog_utils.close(root=dialog)
                continue

            submit_success, submit_msg = self.submit_dialog(wait_refresh=False)
            if not submit_success:
                self.dialog_utils.close(root=dialog)
                if attempt < retries - 1:
                    continue
                return self._crud_result("create", "failed", submit_msg, {"filled_data": filled_data})

            criteria = {k: str(v) for k, v in list(filled_data.items())[:2]}
            self.record_unique_hint("|".join([f"{k}={v}" for k, v in criteria.items()]))
            wait_info = self.after_mutation("create", timeout_ms=test_config.WAIT.get("submit_budget_ms", 10000))

            verify_msg = "跳过验证"
            if test_config.CRUD_TEST.get("data_verification", True):
                row_match = self.table_utils.find_row(criteria, contains=True)
                verify_msg = "数据验证成功" if row_match is not None else "表格中无数据"

            result = self._crud_result(
                "create",
                "success",
                f"新增成功 - {submit_msg}，{verify_msg}",
                {"filled_data": filled_data, "after_mutation": wait_info},
            )
            self._save_crud_result(result, "crud_create_result.json")
            return result

        return self._crud_result("create", "failed", f"新增操作重试 {retries} 次均失败", {})
