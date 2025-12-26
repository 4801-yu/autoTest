"""
测试专用配置
"""
from .settings import settings


class TestConfig:
    """测试配置类"""

    # 测试执行配置
    EXECUTION = {
        "max_workers": 4,  # 最大并行数
        "test_timeout": 300,  # 单个测试超时时间（秒）
        "retry_failed": 1,  # 失败重试次数
        "shuffle_tests": False,  # 是否随机执行测试
    }

    # 报告配置
    REPORT = {
        "html_report": True,
        "json_report": True,
        "junit_report": False,
        "allure_report": False,
        "report_title": "自动化测试报告",
        "report_theme": "standard",
    }

    # 截图配置
    SCREENSHOT = {
        "on_failure": True,
        "on_success": False,
        "on_skip": False,
        "full_page": False,
        "quality": 85,  # 图片质量
    }

    # 断言配置
    ASSERT = {
        "soft_assert": False,  # 是否启用软断言
        "assert_timeout": 5000,  # 断言超时时间
        "ignore_errors": [],  # 忽略的错误类型
    }

    # CRUD 测试配置
    CRUD_TEST = {
        "enable_create": True,
        "enable_read": True,
        "enable_update": True,
        "enable_delete": True,
        "create_retry": 2,
        "delete_confirm": True,
        "data_verification": True,
    }

    # 路径配置
    PATHS = {
        "test_data": str(settings.DATA_DIR / "test_data"),
        "fixtures": str(settings.DATA_DIR / "fixtures"),
        "schemas": str(settings.DATA_DIR / "schemas"),
        "reports": str(settings.REPORTS_DIR),
        "screenshots": str(settings.SCREENSHOTS_DIR),
    }

    @classmethod
    def get_path(cls, path_type: str) -> str:
        """获取路径"""
        return cls.PATHS.get(path_type, "")


test_config = TestConfig()