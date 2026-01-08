# config/settings.py
"""
主配置文件 - 统一管理环境、URL、浏览器、路径（resources/output 口径）
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Any

from utils.paths import (
    BASE_DIR,
    RESOURCES_DIR,
    OUTPUT_DIR,
    LOGS_DIR,
    SCREENSHOTS_DIR,
    RESULTS_DIR,
    EXPORTS_DIR,
    STORAGE_DIR,
    ensure_dirs,
)


@dataclass(frozen=True)
class EnvironmentURLs:
    front_end_url: str
    back_end_url: str
    api_url: str


class Settings:
    def __init__(self) -> None:
        # 环境选择：dev / test / prod
        self.ENV: str = "test"

        # 统一路径口径：resources + output
        self.BASE_DIR: Path = BASE_DIR
        self.RESOURCES_DIR: Path = RESOURCES_DIR
        self.OUTPUT_DIR: Path = OUTPUT_DIR

        # 资源与输出
        self.LOGS_DIR: Path = LOGS_DIR
        self.SCREENSHOTS_DIR: Path = SCREENSHOTS_DIR
        self.RESULTS_DIR: Path = RESULTS_DIR
        self.EXPORTS_DIR: Path = EXPORTS_DIR
        self.STORAGE_DIR: Path = STORAGE_DIR

        # 环境URL配置
        self.ENVIRONMENTS: Dict[str, EnvironmentURLs] = {
            "dev": EnvironmentURLs(
                front_end_url="http://localhost:8080",
                back_end_url="http://localhost:8000",
                api_url="http://localhost:8000/api",
            ),
            "test": EnvironmentURLs(
                front_end_url="http://192.168.3.201:5088",
                back_end_url="http://192.168.3.201:8025",
                api_url="http://test-api.example.com/api",
            ),
            "prod": EnvironmentURLs(
                front_end_url="https://example.com",
                back_end_url="https://api.example.com",
                api_url="https://api.example.com/api",
            ),
        }
        self.current_env: EnvironmentURLs = self.ENVIRONMENTS.get(self.ENV, self.ENVIRONMENTS["dev"])

        # 浏览器配置
        self.BROWSER_CONFIG: Dict[str, Any] = {
            "browser_type": "chromium",  # chromium / firefox / webkit
            "headless": False,
            "slow_mo": 100,
            "timeout": 30000,
            "viewport": {"width": 1920, "height": 1080},
            "no_viewport": True,
            "scale_factor": 0.9,
            "devtools": False,
            "accept_downloads": True,
            "downloads_path": str(self.EXPORTS_DIR),  # 统一放 output/exports
            "browser_args": ["--no-sandbox", "--disable-dev-shm-usage", "--start-maximized"],
            "locale": "zh-CN",
            "color_scheme": "light",
            "storage_state_path": str(self.STORAGE_DIR / "admin.json"),
        }

        # 登录配置（如果后面要多账号，建议迁到 resources/fixtures）
        self.LOGIN_CONFIG = {
            "username": "admin",
            "password": "123456",
        }

        # 日志配置（日志落 output/logs）
        self.LOG_CONFIG = {
            "level": "INFO",
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            "date_format": "%Y-%m-%d %H:%M:%S",
            "file_path": str(self.LOGS_DIR / "test.log"),
            "max_size": 10 * 1024 * 1024,
            "backup_count": 5,
        }

        ensure_dirs()

    @property
    def front_end_url(self) -> str:
        return self.current_env.front_end_url

    @property
    def back_end_url(self) -> str:
        return self.current_env.back_end_url

    @property
    def api_url(self) -> str:
        return self.current_env.api_url


settings = Settings()
