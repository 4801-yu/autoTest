"""
浏览器管理器 - 管理 Playwright 浏览器实例
"""
import asyncio
from typing import Optional, Dict, Any
from pathlib import Path
from contextlib import asynccontextmanager, contextmanager

from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from playwright.sync_api import sync_playwright, BrowserType

from config.settings import settings
from utils.logger import get_logger

logger = get_logger("BrowserManager")


class AsyncBrowserManager:
    """异步浏览器管理器"""

    def __init__(self, browser_type: str = "chromium", **kwargs):
        """
        初始化异步浏览器管理器

        Args:
            browser_type: 浏览器类型 (chromium, firefox, webkit)
            **kwargs: 浏览器配置
        """
        self.browser_type = browser_type
        self.config = {**settings.BROWSER_CONFIG, **kwargs}
        self._playwright = None
        self._browser = None
        self._context = None

    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.stop()

    async def start(self):
        """启动浏览器"""
        try:
            self._playwright = await async_playwright().start()

            # 获取浏览器类型
            browser_class = getattr(self._playwright, self.browser_type)

            # 启动浏览器
            launch_options = self._get_launch_options()
            self._browser = await browser_class.launch(**launch_options)

            logger.info(f"启动 {self.browser_type} 浏览器成功")
            return self._browser

        except Exception as e:
            logger.error(f"启动浏览器失败: {e}")
            raise

    async def stop(self):
        """停止浏览器"""
        try:
            if self._context:
                await self._context.close()
                self._context = None

            if self._browser:
                await self._browser.close()
                self._browser = None

            if self._playwright:
                await self._playwright.stop()
                self._playwright = None

            logger.info("浏览器已停止")

        except Exception as e:
            logger.error(f"停止浏览器失败: {e}")

    def _get_launch_options(self) -> Dict[str, Any]:
        """获取浏览器启动选项"""
        options = {
            "headless": self.config["headless"],
            "slow_mo": self.config["slow_mo"],
            "timeout": self.config["timeout"],
        }

        # 添加视口配置
        if "viewport" in self.config:
            options["viewport"] = self.config["viewport"]

        # 添加下载路径
        if "downloads_path" in self.config:
            options["downloads_path"] = self.config["downloads_path"]

        return options

    async def create_context(self, **kwargs) -> BrowserContext:
        """创建浏览器上下文"""
        if not self._browser:
            raise RuntimeError("浏览器未启动")

        context_options = {
            "viewport": self.config.get("viewport", {"width": 1920, "height": 1080}),
            "ignore_https_errors": True,
            "java_script_enabled": True,
            **kwargs
        }

        self._context = await self._browser.new_context(**context_options)
        logger.info("创建浏览器上下文成功")
        return self._context

    async def new_page(self, context: Optional[BrowserContext] = None, **kwargs) -> Page:
        """创建新页面"""
        if context is None:
            if self._context is None:
                await self.create_context()
            context = self._context

        page = await context.new_page(**kwargs)

        # 设置默认超时
        page.set_default_timeout(self.config["timeout"])
        page.set_default_navigation_timeout(self.config["timeout"])

        logger.info("创建新页面成功")
        return page

    async def take_screenshot(self, page: Page, name: str = None, full_page: bool = False) -> Optional[Path]:
        """截图"""
        try:
            screenshot_dir = settings.SCREENSHOTS_DIR
            screenshot_dir.mkdir(parents=True, exist_ok=True)

            if name is None:
                import time
                name = f"screenshot_{int(time.time())}.png"

            screenshot_path = screenshot_dir / name
            await page.screenshot(path=str(screenshot_path), full_page=full_page)

            logger.info(f"截图已保存: {screenshot_path}")
            return screenshot_path

        except Exception as e:
            logger.error(f"截图失败: {e}")
            return None


class SyncBrowserManager:
    """同步浏览器管理器"""

    def __init__(self, browser_type: str = "chromium", **kwargs):
        """
        初始化同步浏览器管理器

        Args:
            browser_type: 浏览器类型 (chromium, firefox, webkit)
            **kwargs: 浏览器配置
        """
        self.browser_type = browser_type
        self.config = {**settings.BROWSER_CONFIG, **kwargs}
        self._playwright = None
        self._browser = None
        self._context = None

    def __enter__(self):
        """同步上下文管理器入口"""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """同步上下文管理器出口"""
        self.stop()

    def start(self):
        """启动浏览器"""
        try:
            self._playwright = sync_playwright().start()

            # 获取浏览器类型
            browser_class = getattr(self._playwright, self.browser_type)

            # 启动浏览器
            launch_options = self._get_launch_options()
            self._browser = browser_class.launch(**launch_options)

            logger.info(f"启动 {self.browser_type} 浏览器成功")
            return self._browser

        except Exception as e:
            logger.error(f"启动浏览器失败: {e}")
            raise

    def stop(self):
        """停止浏览器"""
        try:
            if self._context:
                self._context.close()
                self._context = None

            if self._browser:
                self._browser.close()
                self._browser = None

            if self._playwright:
                self._playwright.stop()
                self._playwright = None

            logger.info("浏览器已停止")

        except Exception as e:
            logger.error(f"停止浏览器失败: {e}")

    def _get_launch_options(self) -> Dict[str, Any]:
        """获取浏览器启动选项"""
        options = {
            "headless": self.config["headless"],
            "slow_mo": self.config["slow_mo"],
            "timeout": self.config["timeout"],
        }

        # # 添加视口配置
        # if "viewport" in self.config:
        #     options["viewport"] = self.config["viewport"]

        # 添加下载路径
        if "downloads_path" in self.config:
            options["downloads_path"] = self.config["downloads_path"]

        return options

    def create_context(self, **kwargs) -> BrowserContext:
        """创建浏览器上下文"""
        if not self._browser:
            raise RuntimeError("浏览器未启动")

        context_options = {
            "viewport": self.config.get("viewport", {"width": 1920, "height": 1080}),
            "ignore_https_errors": True,
            "java_script_enabled": True,
            **kwargs
        }

        self._context = self._browser.new_context(**context_options)
        logger.info("创建浏览器上下文成功")
        return self._context

    def new_page(self, context: Optional[BrowserContext] = None, **kwargs) -> Page:
        """创建新页面"""
        if context is None:
            if self._context is None:
                self.create_context()
            context = self._context

        page = context.new_page(**kwargs)

        # 设置默认超时
        page.set_default_timeout(self.config["timeout"])
        page.set_default_navigation_timeout(self.config["timeout"])

        logger.info("创建新页面成功")
        return page

    def take_screenshot(self, page: Page, name: str = None, full_page: bool = False) -> Optional[Path]:
        """截图"""
        try:
            screenshot_dir = settings.SCREENSHOTS_DIR
            screenshot_dir.mkdir(parents=True, exist_ok=True)

            if name is None:
                import time
                name = f"screenshot_{int(time.time())}.png"

            screenshot_path = screenshot_dir / name
            page.screenshot(path=str(screenshot_path), full_page=full_page)

            logger.info(f"截图已保存: {screenshot_path}")
            return screenshot_path

        except Exception as e:
            logger.error(f"截图失败: {e}")
            return None

    @contextmanager
    def managed_page(self, **kwargs):
        """
        管理页面生命周期

        Args:
            **kwargs: 页面配置

        Yields:
            Page: Playwright 页面对象
        """
        page = None
        try:
            page = self.new_page(**kwargs)
            yield page
        finally:
            if page:
                page.close()


# 快捷函数
def create_browser_manager(browser_type: str = "chromium", async_mode: bool = False, **kwargs):
    """
    创建浏览器管理器

    Args:
        browser_type: 浏览器类型
        async_mode: 是否异步模式
        **kwargs: 浏览器配置

    Returns:
        浏览器管理器实例
    """
    if async_mode:
        return AsyncBrowserManager(browser_type, **kwargs)
    else:
        return SyncBrowserManager(browser_type, **kwargs)


# 全局浏览器管理器（单例）
class BrowserManager:
    """全局浏览器管理器（单例）"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._sync_manager = None
            cls._instance._async_manager = None
        return cls._instance

    @property
    def sync(self) -> SyncBrowserManager:
        """获取同步浏览器管理器"""
        if self._sync_manager is None:
            self._sync_manager = SyncBrowserManager()
        return self._sync_manager

    @property
    def async_manager(self) -> AsyncBrowserManager:
        """获取异步浏览器管理器"""
        if self._async_manager is None:
            self._async_manager = AsyncBrowserManager()
        return self._async_manager

    def get_sync_context(self):
        """获取同步上下文管理器"""
        return self.sync

    def get_async_context(self):
        """获取异步上下文管理器"""
        return self.async_manager


# 创建全局实例
browser_manager = BrowserManager()

if __name__ == "__main__":
    # 测试同步模式
    print("测试同步浏览器管理器...")
    with SyncBrowserManager(headless=False) as manager:
        page = manager.new_page()
        page.goto("https://www.baidu.com")
        print(f"页面标题: {page.title()}")
        manager.take_screenshot(page, "test_sync.png")

    # 测试异步模式
    print("\n测试异步浏览器管理器...")


    async def test_async():
        async with AsyncBrowserManager(headless=True) as manager:
            page = await manager.new_page()
            await page.goto("https://www.google.com")
            print(f"页面标题: {await page.title()}")
            await manager.take_screenshot(page, "test_async.png")


    asyncio.run(test_async())