# settings.py
"""
主配置文件 - 统一管理所有配置
"""
from pathlib import Path
from typing import Dict, Any

# 项目根目录
BASE_DIR = Path(__file__).parent.parent


class Settings:
    """全局配置类"""

    def __init__(self):
        # 环境配置
        self.ENV = "test"  # 手动指定环境: dev / test / prod

        # 路径配置
        self.DATA_DIR = BASE_DIR / "data"
        self.REPORTS_DIR = BASE_DIR / "reports"
        self.LOGS_DIR = BASE_DIR / "logs"
        self.SCREENSHOTS_DIR = self.REPORTS_DIR / "screenshots"

        # 浏览器配置（手动设置，无需环境变量）
        self.BROWSER_CONFIG = {
            "browser_type": "chromium",  # chromium / firefox / webkit
            "headless": False,  # 是否无头模式
            "slow_mo": 100,  # 操作延迟 ms
            "timeout": 30000,  # 默认超时 ms
            "viewport": {"width": 1920, "height": 1080},
            "no_viewport": True,  # True: 使用浏览器默认大小
            "scale_factor": 0.9,
            "devtools": False,
            "accept_downloads": True,
            "downloads_path": str(BASE_DIR / "downloads"),
            "browser_args": [
                "--no-sandbox", "--disable-dev-shm-usage", '--start-maximized'
            ],
            "locale": "zh-CN",
            "color_scheme": "light",
            "storage_state_path": str(BASE_DIR / "resources" / "storage" / "admin.json"),
        }

        # 测试配置
        self.TEST_CONFIG = {
            "timeout": 30000,
            "retry_count": 2,
            "wait_timeout": 5000,
            "enable_screenshots": True,
            "screenshot_on_failure": True,
        }

        # 登录配置
        self.LOGIN_CONFIG = {
            "username": "admin",
            "password": "123456",
        }

        # 环境URL配置
        self.ENVIRONMENTS = {
            "dev": {
                "front_end_url": "http://localhost:8080",
                "back_end_url": "http://localhost:8000",
                "api_url": "http://localhost:8000/api",
            },
            "test": {
                "front_end_url": "http://192.168.3.201:5088",
                "back_end_url": "http://192.168.3.201:8025",
                "api_url": "http://test-api.example.com/api",
            },
            "prod": {
                "front_end_url": "https://example.com",
                "back_end_url": "https://api.example.com",
                "api_url": "https://api.example.com/api",
            },
        }

        self.current_env = self.ENVIRONMENTS.get(self.ENV, self.ENVIRONMENTS["dev"])

        # 日志配置
        self.LOG_CONFIG = {
            "level": "INFO",
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            "date_format": "%Y-%m-%d %H:%M:%S",
            "file_path": str(self.LOGS_DIR / "test.log"),
            "max_size": 10 * 1024 * 1024,  # 10MB
            "backup_count": 5,
        }

        # 确保目录存在
        self._ensure_directories()

    def _ensure_directories(self):
        directories = [
            self.DATA_DIR,
            self.REPORTS_DIR,
            self.LOGS_DIR,
            self.SCREENSHOTS_DIR,
            self.DATA_DIR / "test_data",
            self.DATA_DIR / "fixtures",
            self.DATA_DIR / "schemas",
            BASE_DIR / "downloads",
            BASE_DIR / "storage",
        ]
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)

    @property
    def front_end_url(self):
        return self.current_env["front_end_url"]

    @property
    def back_end_url(self):
        return self.current_env["back_end_url"]

    @property
    def api_url(self):
        return self.current_env["api_url"]


# 全局配置实例
settings = Settings()
