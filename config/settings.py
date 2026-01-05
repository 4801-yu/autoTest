"""
主配置文件 - 统一管理所有配置
"""
import os
from pathlib import Path
from typing import Dict, Any
import yaml

# 项目根目录
BASE_DIR = Path(__file__).parent.parent


class Settings:
    """全局配置类"""

    def __init__(self):
        # 环境配置
        self.ENV = os.getenv("TEST_ENV", "test")

        # 路径配置
        self.DATA_DIR = BASE_DIR / "data"
        self.REPORTS_DIR = BASE_DIR / "reports"
        self.LOGS_DIR = BASE_DIR / "logs" / "test_logs"
        self.SCREENSHOTS_DIR = self.REPORTS_DIR / "screenshots"

        # 浏览器配置
        self.BROWSER_CONFIG = {
            "headless": os.getenv("HEADLESS", "false").lower() == "true",
            "slow_mo": int(os.getenv("SLOW_MO", "0")),
            "viewport": {"width": 1920, "height": 1080},
            "timeout": 30000,
            "downloads_path": str("C:\\export-test")
        }

        # 测试配置
        self.TEST_CONFIG = {
            "timeout": 30000,
            "retry_count": 2,
            "wait_timeout": 5000,
            "enable_screenshots": True,
            "screenshot_on_failure": True,
        }

        # 环境URL配置
        self.ENVIRONMENTS = {
            "dev": {
                "front_end_url": "http://localhost:8080",
                "back_end_url": "http://localhost:8000",
                "api_url": "http://localhost:8000/api",
            },
            "test": {
                "front_end_url": "http://192.168.3.200:5034",
                "back_end_url": "http://192.168.3.200:8072",
                "api_url": "http://test-api.example.com/api",
            },
            "prod": {
                "front_end_url": "https://example.com",
                "back_end_url": "https://api.example.com",
                "api_url": "https://api.example.com/api",
            }
        }

        # 当前环境配置
        self.current_env = self.ENVIRONMENTS.get(self.ENV, self.ENVIRONMENTS["dev"])

        # 日志配置
        self.LOG_CONFIG = {
            "level": os.getenv("LOG_LEVEL", "INFO"),
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            "date_format": "%Y-%m-%d %H:%M:%S",
            "file_path": str(self.LOGS_DIR / "test.log"),
            "max_size": 10 * 1024 * 1024,  # 10MB
            "backup_count": 5,
        }

        # 确保目录存在
        self._ensure_directories()

    def _ensure_directories(self):
        """确保必要的目录存在"""
        directories = [
            self.DATA_DIR,
            self.REPORTS_DIR,
            self.LOGS_DIR,
            self.SCREENSHOTS_DIR,
            self.DATA_DIR / "test_data",
            self.DATA_DIR / "fixtures",
            self.DATA_DIR / "schemas",
            BASE_DIR / "downloads",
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

    def load_yaml_config(self, file_path: str) -> Dict[str, Any]:
        """加载 YAML 配置文件"""
        config_file = BASE_DIR / file_path
        if config_file.exists():
            with open(config_file, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        return {}


# 全局配置实例
settings = Settings()
