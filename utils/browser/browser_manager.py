"""
BrowserManager - Production Ready Playwright Browser Manager
"""

import asyncio
from typing import Optional, Dict, Any
from pathlib import Path
from contextlib import contextmanager

from playwright.sync_api import sync_playwright, BrowserContext, Page
from playwright.async_api import async_playwright, Browser as AsyncBrowser, BrowserContext as AsyncContext, Page as AsyncPage

from config.settings import settings
from utils.logger import get_logger

logger = get_logger("BrowserManager")

VALID_BROWSERS = ("chromium", "firefox", "webkit")


# =========================
# 公共工具
# =========================

def _normalize_storage_path(path: Optional[Any]) -> Optional[Path]:
    if not path:
        return None
    p = Path(path)
    return p if p.exists() else None


def _validate_browser_type(browser_type: str):
    if browser_type not in VALID_BROWSERS:
        raise ValueError(f"不支持的浏览器类型: {browser_type}, 支持: {VALID_BROWSERS}")


# =========================
# 同步 BrowserManager
# =========================

class SyncBrowserManager:
    """生产级同步浏览器管理器"""

    def __init__(self, **overrides):
        self.config: Dict[str, Any] = {**settings.BROWSER_CONFIG, **overrides}
        self.browser_type: str = self.config.get("browser_type", "chromium")
        _validate_browser_type(self.browser_type)

        self._playwright = None
        self._browser = None
        self._context: Optional[BrowserContext] = None

    # ---- context manager ----

    def __enter__(self) -> "SyncBrowserManager":
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        return False

    # ---- lifecycle ----

    def start(self):
        logger.info(f"启动浏览器: {self.browser_type}")
        self._playwright = sync_playwright().start()
        launcher = getattr(self._playwright, self.browser_type)
        self._browser = launcher.launch(**self._launch_options())
        return self._browser

    def stop(self):
        for obj, action in (
            (self._context, "close"),
            (self._browser, "close"),
            (self._playwright, "stop"),
        ):
            try:
                if obj:
                    getattr(obj, action)()
            except Exception as e:
                logger.warning(f"资源清理异常: {e}")
        self._context = self._browser = self._playwright = None

    # ---- browser / context ----

    def _launch_options(self) -> Dict[str, Any]:
        opts = {
            "headless": self.config.get("headless", False),
            "slow_mo": self.config.get("slow_mo", 100),
            "timeout": self.config.get("timeout", 30000),
            "devtools": self.config.get("devtools", True),
        }

        args = list(self.config.get("browser_args", []))
        scale = self.config.get("scale_factor", 1)
        if scale != 1:
            args.append(f"--force-device-scale-factor={scale}")
        if args:
            opts["args"] = args

        if self.config.get("downloads_path"):
            opts["downloads_path"] = self.config["downloads_path"]

        return opts

    def create_context(self, **kwargs) -> BrowserContext:
        if not self._browser:
            raise RuntimeError("浏览器未启动")

        storage = _normalize_storage_path(self.config.get("storage_state_path"))

        options = {
            "no_viewport": self.config.get("no_viewport", False),
            "locale": self.config.get("locale"),
            "color_scheme": self.config.get("color_scheme"),
            "accept_downloads": self.config.get("accept_downloads", True),
            **kwargs,
        }

        if storage:
            options["storage_state"] = str(storage)

        self._context = self._browser.new_context(**options)
        self._context.set_default_timeout(self.config.get("timeout", 30000))
        return self._context

    # ---- page ----

    def new_page(self, context: Optional[BrowserContext] = None) -> Page:
        if context is None:
            if not self._context:
                self.create_context()
            context = self._context

        page = context.new_page()
        page.set_default_timeout(self.config.get("timeout", 30000))
        page.set_default_navigation_timeout(self.config.get("timeout", 30000))
        return page

    @contextmanager
    def managed_page(self) -> Page:
        page = self.new_page()
        try:
            yield page
        finally:
            page.close()

    # ---- utils ----

    def save_storage_state(self, path: Optional[Path] = None):
        if self._context:
            save_path = path or self.config.get("storage_state_path")
            if save_path:
                self._context.storage_state(path=str(save_path))


# =========================
# 异步 BrowserManager
# =========================

class AsyncBrowserManager:
    """生产级异步浏览器管理器"""

    def __init__(self, **overrides):
        self.config: Dict[str, Any] = {**settings.BROWSER_CONFIG, **overrides}
        self.browser_type: str = self.config.get("browser_type", "chromium")
        _validate_browser_type(self.browser_type)

        self._playwright = None
        self._browser: Optional[AsyncBrowser] = None
        self._context: Optional[AsyncContext] = None

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()

    async def start(self):
        logger.info(f"启动浏览器(async): {self.browser_type}")
        self._playwright = await async_playwright().start()
        launcher = getattr(self._playwright, self.browser_type)
        self._browser = await launcher.launch(**self._launch_options())
        return self._browser

    async def stop(self):
        for obj, action in (
            (self._context, "close"),
            (self._browser, "close"),
            (self._playwright, "stop"),
        ):
            try:
                if obj:
                    await getattr(obj, action)()
            except Exception as e:
                logger.warning(f"资源清理异常: {e}")
        self._context = self._browser = self._playwright = None

    def _launch_options(self) -> Dict[str, Any]:
        opts = {
            "headless": self.config.get("headless", True),
            "slow_mo": self.config.get("slow_mo", 0),
            "timeout": self.config.get("timeout", 30000),
            "devtools": self.config.get("devtools", False),
        }

        args = list(self.config.get("browser_args", []))
        scale = self.config.get("scale_factor", 1)
        if scale != 1:
            args.append(f"--force-device-scale-factor={scale}")
        if args:
            opts["args"] = args

        if self.config.get("downloads_path"):
            opts["downloads_path"] = self.config["downloads_path"]

        return opts

    async def create_context(self, **kwargs) -> AsyncContext:
        if not self._browser:
            raise RuntimeError("浏览器未启动")

        storage = _normalize_storage_path(self.config.get("storage_state_path"))

        options = {
            "viewport": self.config.get("viewport"),
            "locale": self.config.get("locale"),
            "accept_downloads": self.config.get("accept_downloads", True),
            "ignore_https_errors": True,
            **kwargs,
        }

        if storage:
            options["storage_state"] = str(storage)

        self._context = await self._browser.new_context(**options)
        self._context.set_default_timeout(self.config.get("timeout", 30000))
        return self._context

    async def new_page(self, context: Optional[AsyncContext] = None) -> AsyncPage:
        if context is None:
            if not self._context:
                await self.create_context()
            context = self._context

        page = await context.new_page()
        page.set_default_timeout(self.config.get("timeout", 30000))
        page.set_default_navigation_timeout(self.config.get("timeout", 30000))
        return page

    async def save_storage_state(self, path: Optional[Path] = None):
        if self._context:
            save_path = path or self.config.get("storage_state_path")
            if save_path:
                await self._context.storage_state(path=str(save_path))
