"""
基础页面类 - 所有页面对象的基类
"""
from typing import Optional, List, Dict, Any
from playwright.sync_api import Page

from config.settings import settings
from utils.element.element_finder import ElementFinder
from utils.logger import get_logger

logger = get_logger("BasePage")


class BasePage:
    """基础页面类 - 所有页面对象的基类"""

    def __init__(self, page: Page, finder: Optional[ElementFinder] = None):
        """
        初始化基础页面

        Args:
            page: Playwright页面对象
            finder: 元素查找器
        """
        self.page = page
        self.finder = finder or ElementFinder(page)

        # 页面URL（由子类设置）
        self.url = None

        # 页面元素选择器（由子类设置）
        self.selectors = {}

    def navigate(self):
        """导航到页面"""
        if self.url:
            self.page.goto(self.url)
            self.page.wait_for_load_state("networkidle")
            logger.info(f"已导航到页面: {self.url}")
        else:
            logger.error("页面URL未设置")

    def wait_for_loading(self, timeout: int = 5000):
        """等待页面加载完成"""
        try:
            self.page.wait_for_load_state("networkidle", timeout=timeout)
        except:
            pass

    def get_title(self) -> str:
        """获取页面标题"""
        return self.page.title()

    def get_url(self) -> str:
        """获取当前URL"""
        return self.page.url

    def refresh(self):
        """刷新页面"""
        self.page.reload()
        self.wait_for_loading()

    def take_screenshot(self, filename: str = None):
        """截图"""
        import time
        from pathlib import Path
        from config.settings import settings

        screenshot_dir = settings.SCREENSHOTS_DIR
        screenshot_dir.mkdir(parents=True, exist_ok=True)

        if filename is None:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            page_name = self.__class__.__name__.lower().replace("page", "")
            filename = f"{page_name}_{timestamp}.png"

        screenshot_path = screenshot_dir / filename
        self.page.screenshot(path=str(screenshot_path), full_page=True)
        logger.info(f"页面截图: {screenshot_path}")

        return screenshot_path

    def is_element_visible(self, selector: str) -> bool:
        """检查元素是否可见"""
        return self.finder.exists(selector)

    def get_element_text(self, selector: str) -> str:
        """获取元素文本"""
        return self.finder.get_text(selector)

    def click_element(self, selector: str):
        """点击元素"""
        self.finder.click(selector)

    def fill_input(self, selector: str, text: str):
        """填充输入框"""
        self.finder.fill(selector, text)

    def select_option(self, selector: str, value: str):
        """选择下拉选项"""
        self.finder.select_option(selector, value)

    def wait_for_element(self, selector: str, timeout: int = 5000):
        """等待元素出现"""
        self.finder.wait_for_element(selector, timeout=timeout)

    def wait_for_element_disappear(self, selector: str, timeout: int = 5000):
        """等待元素消失"""
        self.finder.wait_for_element_hide(selector, timeout=timeout)