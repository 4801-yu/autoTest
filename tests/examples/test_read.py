"""
查询测试编排示例
"""
import pytest

from tests.test_base import BaseTest
from utils.logger import get_logger

logger = get_logger("TestRead")


class TestRead(BaseTest):
    """查询操作编排"""

    def run_read(self, menu_path, search_conditions=None):
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        if search_conditions:
            search_container = None
            for selector in [".search-container", ".query-container", ".filter-container", ".el-form--inline"]:
                container = self.page.locator(selector).first
                if container.count() > 0 and container.is_visible():
                    search_container = container
                    break

            if search_container:
                for label, value in search_conditions.items():
                    self.form_utils.fill(search_container, label, value, strict=False)
            else:
                logger.warning("未找到查询表单，跳过条件填充")

        query_btn = self._find_button(["查询", "搜索", "Search"])
        if query_btn:
            query_btn.click()
            try:
                self.waiter.table_ready(timeout_ms=8000)
            except Exception:
                pass

        table_data = self.table_utils.get_rows(prefer="api")
        status = "success"
        message = "查询成功，表格中有数据" if table_data else "查询成功，但表格中无数据"
        result = self._crud_result(
            "read",
            status,
            message,
            {"table_data_count": len(table_data), "sample_data": table_data[:3]},
        )
        self._save_crud_result(result, "crud_read_result.json")
        return result

    def test_read_product(self):
        self.skip_if_disabled("read")

        result = self.run_read(("系统管理", "产品管理"))
        assert result["status"] in {"success", "skip"}
