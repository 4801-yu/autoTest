"""
元素查找器 - 智能混合定位策略
"""
import time
from typing import Optional, List, Tuple, Dict, Any, Callable, Union
from functools import wraps

from playwright.sync_api import Page, Locator, TimeoutError
from config.settings import settings
from config.element_config import element_config
from utils.logger import get_logger
from utils.decorators import retry

logger = get_logger("ElementFinder")


class ElementNotFoundError(Exception):
    """元素未找到异常"""
    pass


class MultipleElementsFoundError(Exception):
    """找到多个匹配元素异常"""
    pass


class ElementFinder:
    """智能元素查找器 - 混合使用多种定位策略"""

    def __init__(self, page: Page, config: Optional[Dict] = None):
        """
        初始化元素查找器

        Args:
            page: Playwright 页面对象
            config: 配置字典
        """
        self.page = page
        self.config = config or {}
        self._finder_cache = {}  # 查找结果缓存

    def _log(self, level: str, message: str, **kwargs):
        """统一的日志方法"""
        log_method = getattr(logger, level.lower(), logger.info)
        log_method(message, **kwargs)

    # ================= 核心查找方法 =================

    @retry(max_attempts=3, delay=0.5)
    def find_one(self, selector: str, by: str = "css", **kwargs) -> Locator:
        """
        查找单个元素的统一方法

        Args:
            selector: 选择器
            by: 定位方式 ('css', 'xpath', 'text', 'placeholder', 'role', 'label')
            **kwargs: 额外参数

        Returns:
            Locator 对象

        Raises:
            ElementNotFoundError: 元素未找到
        """
        cache_key = f"{by}:{selector}:{str(kwargs)}"
        if cache_key in self._finder_cache:
            cached = self._finder_cache[cache_key]
            if cached.count() > 0 and cached.first.is_visible():
                return cached.first

        locator = self._create_locator(selector, by, **kwargs)
        count = locator.count()

        if count == 0:
            raise ElementNotFoundError(f"元素未找到: {by}='{selector}'")
        if count > 1:
            self._log("warning", f"找到多个匹配元素，使用第一个: {by}='{selector}'  (count={count})")

        self._finder_cache[cache_key] = locator
        return locator.first

    @retry(max_attempts=2, delay=0.3)
    def find_all(self, selector: str, by: str = "css", **kwargs) -> List[Locator]:
        """
        查找多个元素的统一方法

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数

        Returns:
            Locator 列表
        """
        locator = self._create_locator(selector, by, **kwargs)
        elements = locator.all()

        if not elements:
            raise ElementNotFoundError(f"元素未找到: {by}='{selector}'")

        return elements

    def _create_locator(self, selector: str, by: str, **kwargs) -> Locator:
        """创建 Locator 对象"""
        by = by.lower()

        if by == "css":
            return self.page.locator(selector)
        elif by == "xpath":
            return self.page.locator(f"xpath={selector}")
        elif by == "text":
            exact = kwargs.get("exact", False)
            return self.page.get_by_text(selector, exact=exact)
        elif by == "placeholder":
            return self.page.get_by_placeholder(selector)
        elif by == "role":
            name = kwargs.get("name", "")
            return self.page.get_by_role(selector, name=name)
        elif by == "label":
            return self.page.get_by_label(selector)
        elif by == "id":
            return self.page.locator(f"#{selector}")
        elif by == "data-test":
            return self.page.locator(f"[data-test='{selector}']")
        elif by == "data-id":
            return self.page.locator(f"[data-id='{selector}']")
        else:
            raise ValueError(f"不支持的定位方式: {by}")

    # ================= 快捷方法 =================

    def by_css(self, selector: str) -> Locator:
        """CSS 定位"""
        return self.find_one(selector, by="css")

    def by_xpath(self, xpath: str) -> Locator:
        """XPath 定位"""
        return self.find_one(xpath, by="xpath")

    def by_text(self, text: str, exact: bool = False) -> Locator:
        """文本定位"""
        return self.find_one(text, by="text", exact=exact)

    def by_placeholder(self, placeholder: str) -> Locator:
        """placeholder 定位"""
        return self.find_one(placeholder, by="placeholder")

    def by_role(self, role: str, name: str = "") -> Locator:
        """role 定位"""
        return self.find_one(role, by="role", name=name)

    def by_label(self, label: str) -> Locator:
        """label 定位"""
        return self.find_one(label, by="label")

    def by_id(self, element_id: str) -> Locator:
        """ID 定位"""
        return self.find_one(element_id, by="id")

    def by_data_test(self, data_test: str) -> Locator:
        """data-test 定位"""
        return self.find_one(data_test, by="data-test")

    # 批量方法
    def by_css_all(self, selector: str) -> List[Locator]:
        """CSS 批量定位"""
        return self.find_all(selector, by="css")

    def by_xpath_all(self, xpath: str) -> List[Locator]:
        """XPath 批量定位"""
        return self.find_all(xpath, by="xpath")

    def by_text_all(self, text: str, exact: bool = False) -> List[Locator]:
        """文本批量定位"""
        return self.find_all(text, by="text", exact=exact)

    # ================= 智能查找方法 =================

    def find_button(self, text: str, **kwargs) -> Optional[Locator]:
        """
        智能查找按钮

        Args:
            text: 按钮文本或关键词
            **kwargs: 额外参数

        Returns:
            找到的按钮或 None
        """
        button_texts = element_config.BUTTON_TEXTS

        # 检查是否为已知按钮类型
        for button_type, texts in button_texts.items():
            if text in texts:
                text = texts[0]  # 使用第一个文本

        # 多种查找策略
        strategies = [
            # XPath 策略
            lambda: self._safe_find(f"//button[.//span[normalize-space()='{text}']]", "xpath"),
            lambda: self._safe_find(f"//button[normalize-space()='{text}']", "xpath"),
            lambda: self._safe_find(f"//a[.//span[normalize-space()='{text}']]", "xpath"),
            # 文本策略
            lambda: self._safe_find(text, "text", exact=True),
            lambda: self._safe_find(text, "text", exact=False),
            # CSS 策略
            lambda: self._safe_find(f"button:has-text('{text}')", "css"),
            lambda: self._safe_find(f"a:has-text('{text}')", "css"),
            # 主按钮样式
            lambda: self._safe_find(
                f"//button[contains(@class,'el-button--primary') and .//span[contains(text(),'{text}')]]", "xpath"),
        ]

        for strategy in strategies:
            try:
                element = strategy()
                if element and element.is_visible() and element.is_enabled():
                    self._log("debug", f"找到按钮: {text}")
                    return element
            except Exception as e:
                continue

        return None

    def find_form_field(self, label: str, in_dialog: bool = False) -> Optional[Locator]:
        """
        智能查找表单字段

        Args:
            label: 字段标签
            in_dialog: 是否在弹窗中查找

        Returns:
            找到的字段元素或 None
        """
        container = self._get_current_container(in_dialog)
        if not container:
            return None

        # 多种查找策略
        strategies = [
            # 通过 label 查找
            lambda: self._find_by_label(container, label),
            # 通过 placeholder 查找
            lambda: self._find_by_placeholder(container, label),
            # 通过相邻文本查找
            lambda: self._find_by_adjacent_text(container, label),
        ]

        for strategy in strategies:
            try:
                element = strategy()
                if element and element.is_visible():
                    self._log("debug", f"找到表单字段: {label}")
                    return element
            except Exception as e:
                continue

        return None

    def find_in_dialog(self, selector: str, by: str = "css") -> Optional[Locator]:
        """
        在弹窗中查找元素

        Args:
            selector: 选择器
            by: 定位方式

        Returns:
            找到的元素或 None
        """
        dialog = self._get_current_dialog()
        if not dialog:
            return None

        try:
            if by == "xpath":
                element = dialog.locator(f"xpath={selector}").first
            else:
                element = dialog.locator(selector).first

            if element.is_visible():
                return element
        except:
            pass

        return None

    # ================= 辅助方法 =================

    def _safe_find(self, selector: str, by: str = "css", **kwargs) -> Optional[Locator]:
        """
        安全查找，不抛出异常

        Returns:
            找到的元素或 None
        """
        try:
            return self.find_one(selector, by, **kwargs)
        except ElementNotFoundError:
            return None

    def _get_current_dialog(self) -> Optional[Locator]:
        """获取当前可见的弹窗"""
        try:
            dialogs = self.page.locator(
                ".el-dialog:visible, .el-drawer:visible, .vxe-modal--box:visible"
            ).all()
            if dialogs:
                return dialogs[-1]  # 返回最上层的弹窗
        except:
            pass
        return None

    def _get_current_container(self, in_dialog: bool) -> Union[Page, Locator]:
        """获取当前容器"""
        if in_dialog:
            dialog = self._get_current_dialog()
            return dialog if dialog else self.page
        return self.page

    def _find_by_label(self, container, label: str) -> Optional[Locator]:
        """通过 label 查找字段"""
        try:
            # 查找包含 label 的表单项
            form_items = container.locator(".el-form-item").all()
            for item in form_items:
                if not item.is_visible():
                    continue

                label_el = item.locator(".el-form-item__label").first
                if label_el.count() > 0:
                    label_text = label_el.inner_text().strip().rstrip(":：")
                    if label_text == label:
                        content = item.locator(".el-form-item__content").first
                        if content.count() > 0:
                            return content
        except:
            pass
        return None

    def _find_by_placeholder(self, container, placeholder: str) -> Optional[Locator]:
        """通过 placeholder 查找字段"""
        try:
            # 查找输入框
            inputs = container.locator(f"input[placeholder*='{placeholder}']").all()
            for input_el in inputs:
                if input_el.is_visible():
                    return input_el

            # 查找文本域
            textareas = container.locator(f"textarea[placeholder*='{placeholder}']").all()
            for textarea in textareas:
                if textarea.is_visible():
                    return textarea
        except:
            pass
        return None

    def _find_by_adjacent_text(self, container, text: str) -> Optional[Locator]:
        """通过相邻文本查找字段"""
        try:
            # 查找包含文本的元素，然后找相邻的输入框
            elements = container.locator(f":has-text('{text}')").all()
            for element in elements:
                if element.is_visible():
                    # 找相邻的 input 或 textarea
                    sibling = element.locator("+ input, + textarea").first
                    if sibling.count() > 0 and sibling.is_visible():
                        return sibling
        except:
            pass
        return None

    # ================= 等待方法 =================

    def wait_until_visible(self, selector: str, by: str = "css",
                           timeout: int = None) -> bool:
        """
        等待元素可见

        Args:
            selector: 选择器
            by: 定位方式
            timeout: 超时时间（毫秒）

        Returns:
            是否可见
        """
        timeout = timeout or element_config.TIMEOUTS["element"]

        try:
            element = self.find_one(selector, by)
            element.wait_for(state="visible", timeout=timeout)
            return True
        except Exception as e:
            self._log("debug", f"等待元素可见失败: {e}")
            return False

    def wait_until_hidden(self, selector: str, by: str = "css",
                          timeout: int = None) -> bool:
        """
        等待元素隐藏

        Args:
            selector: 选择器
            by: 定位方式
            timeout: 超时时间（毫秒）

        Returns:
            是否隐藏
        """
        timeout = timeout or element_config.TIMEOUTS["element"]

        try:
            element = self.find_one(selector, by)
            element.wait_for(state="hidden", timeout=timeout)
            return True
        except Exception as e:
            self._log("debug", f"等待元素隐藏失败: {e}")
            return False

    def wait_for_dialog(self, timeout: int = None) -> bool:
        """
        等待弹窗出现

        Args:
            timeout: 超时时间（毫秒）

        Returns:
            是否出现
        """
        timeout = timeout or element_config.TIMEOUTS["dialog"]

        try:
            self.page.wait_for_selector(
                ".el-dialog:visible, .el-drawer:visible",
                state="visible",
                timeout=timeout
            )
            return True
        except:
            return False

    def get_validation_error(self) -> str:
        """获取表单验证错误信息"""
        selectors = [
            ".el-form-item__error",
            ".el-message--error",
            ".el-notification--error",
            ".el-message-box__message",
        ]

        for selector in selectors:
            try:
                elements = self.page.locator(selector).all()
                for element in elements:
                    if element.is_visible():
                        text = element.inner_text().strip()
                        if text:
                            return text
            except Exception:
                continue

        return ""

    def check_success_message(self, timeout: int = 3000) -> bool:
        """检查是否出现成功提示"""
        selectors = [
            ".el-message--success",
            ".el-notification--success",
            ".el-message-box__message",
        ]

        end_time = time.time() + (timeout / 1000)
        while time.time() < end_time:
            for selector in selectors:
                try:
                    elements = self.page.locator(selector).all()
                    for element in elements:
                        if element.is_visible():
                            return True
                except Exception:
                    continue
            time.sleep(0.2)

        return False

    # ================= 检查方法 =================

    def exists(self, selector: str, by: str = "css") -> bool:
        """
        检查元素是否存在

        Args:
            selector: 选择器
            by: 定位方式

        Returns:
            是否存在
        """
        try:
            element = self._safe_find(selector, by)
            return element is not None and element.is_visible()
        except:
            return False

    def is_enabled(self, selector: str, by: str = "css") -> bool:
        """
        检查元素是否可用

        Args:
            selector: 选择器
            by: 定位方式

        Returns:
            是否可用
        """
        try:
            element = self.find_one(selector, by)
            return element.is_enabled()
        except:
            return False

    def is_checked(self, selector: str, by: str = "css") -> bool:
        """
        检查元素是否选中

        Args:
            selector: 选择器
            by: 定位方式

        Returns:
            是否选中
        """
        try:
            element = self.find_one(selector, by)
            return element.is_checked()
        except:
            return False

    # ================= 其他实用方法 =================

    def clear_cache(self):
        """清空查找缓存"""
        self._finder_cache.clear()

    def home(self, front_end_url: str):
        """导航到首页"""
        self.page.goto(f"{front_end_url}/home")

    def wait(self, timeout: int):
        """等待指定时间（毫秒）"""
        self.page.wait_for_timeout(timeout)

    def get_element_count(self, selector: str, by: str = "css") -> int:
        """
        获取元素数量

        Args:
            selector: 选择器
            by: 定位方式

        Returns:
            元素数量
        """
        try:
            locator = self._create_locator(selector, by)
            return locator.count()
        except:
            return 0


# 创建全局实例的快捷函数
def create_element_finder(page: Page, config: Optional[Dict] = None) -> ElementFinder:
    """
    创建元素查找器

    Args:
        page: Playwright 页面对象
        config: 配置字典

    Returns:
        元素查找器实例
    """
    return ElementFinder(page, config)


if __name__ == "__main__":
    # 测试元素查找器
    from utils.browser.browser_manager import SyncBrowserManager

    print("测试元素查找器...")
    with SyncBrowserManager(headless=True) as manager:
        page = manager.new_page()
        finder = ElementFinder(page)

        # 导航到测试页面
        page.goto("https://www.baidu.com")

        # 测试各种查找方法
        try:
            # CSS 查找
            input_element = finder.by_css("#kw")
            print(f"找到输入框: {input_element.count()}")

            # 文本查找
            baidu_link = finder.by_text("百度一下")
            print(f"找到按钮: {baidu_link.count()}")

            # XPath 查找
            logo = finder.by_xpath("//div[@id='lg']")
            print(f"找到Logo: {logo.count()}")

            # 智能查找按钮
            button = finder.find_button("百度一下")
            print(f"智能找到按钮: {button is not None}")

        except Exception as e:
            print(f"测试出错: {e}")

        print("测试完成")
