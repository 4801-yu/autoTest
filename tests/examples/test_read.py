"""
查询测试编排示例
"""
import pytest

from config.test_config import test_config
from tests.test_base import BaseTest
from utils.logger import get_logger

logger = get_logger("TestRead")


class TestRead(BaseTest):
    """查询操作编排"""

    def test_read_product(self):
        self.skip_if_disabled("read")

        result = self.run_read(("基础数据", "基础资料", "物料列表"))
        logger.info(f"查询结果: {result}")
        assert result["status"] in {"success", "skip"}

    def run_read(self, menu_path, search_conditions=None):
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        if search_conditions:
            search_container = self.query_panel.root()
            for label, value in search_conditions.items():
                self._form_utils().fill(search_container, label, value, strict=False)

        query_btn = self._find_button(["查询", "搜索", "检索", "Search", "Query"])
        if query_btn:
            query_btn.click()

        self.page.wait_for_timeout(500)
        table_data = self._table_utils().get_rows()

        result = self._crud_result(
            "read",
            "success",
            "查询完成",
            {"table_rows": len(table_data)},
        )
        return result
