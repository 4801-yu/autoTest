"""
更新测试编排示例
"""
from tests.test_base import BaseTest


class TestUpdate(BaseTest):
    """更新操作编排"""

    def test_update_first_row(self):
        self.skip_if_disabled("update")

        result = self.run_update(("系统管理", "产品管理"), row_index=0)
        assert result["status"] in {"success", "skip"}
