from tests.test_base import BaseTest


class TestExport(BaseTest):
    """导出测试类"""
    def test_export_data(self, page, finder):
        """测试导出数据"""
        finder.home(self.front_end_url)
        finder.wait(60000)