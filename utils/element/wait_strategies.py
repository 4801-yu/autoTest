"""
等待策略模块 - 提供多种等待策略
"""
import time
import math
from typing import Callable, Optional, Union, Any
from enum import Enum

from playwright.sync_api import Page, Locator
from config.element_config import element_config
from utils.logger import get_logger

logger = get_logger("WaitStrategies")


class WaitStrategy(Enum):
    """等待策略枚举"""
    FIXED = "fixed"  # 固定间隔
    EXPONENTIAL = "exponential"  # 指数退避
    FIBONACCI = "fibonacci"  # 斐波那契
    POLLING = "polling"  # 轮询
    LINEAR = "linear"  # 线性增长


class WaitManager:
    """等待管理器"""

    def __init__(self, page: Page):
        """
        初始化等待管理器

        Args:
            page: Playwright 页面对象
        """
        self.page = page

    def wait_for(self, condition: Callable[[], bool],
                 timeout: float = None,
                 strategy: WaitStrategy = WaitStrategy.FIXED,
                 interval: float = 0.5,
                 **kwargs) -> bool:
        """
        等待条件成立

        Args:
            condition: 条件函数
            timeout: 超时时间（秒）
            strategy: 等待策略
            interval: 基础间隔时间（秒）
            **kwargs: 策略特定参数

        Returns:
            是否成功
        """
        timeout = timeout or element_config.TIMEOUTS["element"] / 1000
        start_time = time.time()
        attempt = 0

        while time.time() - start_time < timeout:
            try:
                if condition():
                    elapsed = time.time() - start_time
                    logger.debug(f"等待条件成立，耗时: {elapsed:.3f}秒")
                    return True
            except Exception as e:
                logger.debug(f"检查条件时出错: {e}")

            # 计算等待时间
            wait_time = self._calculate_wait_time(strategy, attempt, interval, **kwargs)
            time.sleep(wait_time)
            attempt += 1

        elapsed = time.time() - start_time
        logger.warning(f"等待超时，耗时: {elapsed:.3f}秒")
        return False

    def _calculate_wait_time(self, strategy: WaitStrategy, attempt: int,
                             interval: float, **kwargs) -> float:
        """
        计算等待时间

        Args:
            strategy: 等待策略
            attempt: 尝试次数
            interval: 基础间隔
            **kwargs: 策略参数

        Returns:
            等待时间（秒）
        """
        if strategy == WaitStrategy.FIXED:
            return interval

        elif strategy == WaitStrategy.EXPONENTIAL:
            backoff = kwargs.get("backoff", 1.5)
            max_interval = kwargs.get("max_interval", 5.0)
            wait_time = interval * (backoff ** attempt)
            return min(wait_time, max_interval)

        elif strategy == WaitStrategy.FIBONACCI:
            # 斐波那契数列
            fib_sequence = [0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55]
            index = min(attempt, len(fib_sequence) - 1)
            return fib_sequence[index] * interval

        elif strategy == WaitStrategy.POLLING:
            # 轮询策略，逐渐增加间隔
            max_interval = kwargs.get("max_interval", 2.0)
            increase = kwargs.get("increase", 0.1)
            wait_time = interval + (attempt * increase)
            return min(wait_time, max_interval)

        elif strategy == WaitStrategy.LINEAR:
            # 线性增长
            slope = kwargs.get("slope", 0.2)
            max_interval = kwargs.get("max_interval", 3.0)
            wait_time = interval + (attempt * slope)
            return min(wait_time, max_interval)

        else:
            return interval

    # ================= 常用等待方法 =================

    def wait_for_element(self, selector: str, by: str = "css",
                         timeout: float = None,
                         state: str = "visible") -> bool:
        """
        等待元素

        Args:
            selector: 选择器
            by: 定位方式
            timeout: 超时时间
            state: 元素状态

        Returns:
            是否成功
        """
        from .element_finder import create_element_finder
        finder = create_element_finder(self.page)

        def condition():
            try:
                if by == "xpath":
                    locator = self.page.locator(f"xpath={selector}")
                else:
                    locator = self.page.locator(selector)

                if state == "visible":
                    return locator.count() > 0 and locator.first.is_visible()
                elif state == "hidden":
                    return locator.count() == 0 or not locator.first.is_visible()
                elif state == "attached":
                    return locator.count() > 0
                elif state == "detached":
                    return locator.count() == 0
                else:
                    return locator.count() > 0
            except:
                return False

        return self.wait_for(condition, timeout)

    def wait_for_text(self, text: str, timeout: float = None,
                      exact: bool = False) -> bool:
        """
        等待文本出现

        Args:
            text: 文本内容
            timeout: 超时时间
            exact: 是否精确匹配

        Returns:
            是否成功
        """

        def condition():
            try:
                if exact:
                    locator = self.page.get_by_text(text, exact=True)
                else:
                    locator = self.page.get_by_text(text)
                return locator.count() > 0 and locator.first.is_visible()
            except:
                return False

        return self.wait_for(condition, timeout)

    def wait_for_url(self, url_pattern: str, timeout: float = None) -> bool:
        """
        等待URL匹配模式

        Args:
            url_pattern: URL模式
            timeout: 超时时间

        Returns:
            是否成功
        """

        def condition():
            current_url = self.page.url
            return url_pattern in current_url

        return self.wait_for(condition, timeout)

    def wait_for_page_load(self, timeout: float = None) -> bool:
        """
        等待页面加载完成

        Args:
            timeout: 超时时间

        Returns:
            是否成功
        """

        def condition():
            try:
                # 检查文档就绪状态
                ready_state = self.page.evaluate("document.readyState")
                return ready_state == "complete"
            except:
                return False

        return self.wait_for(condition, timeout)

    def wait_for_network_idle(self, timeout: float = None) -> bool:
        """
        等待网络空闲

        Args:
            timeout: 超时时间

        Returns:
            是否成功
        """
        # Playwright 已经提供了 wait_for_load_state，这里使用它
        try:
            self.page.wait_for_load_state("networkidle", timeout=timeout * 1000 if timeout else None)
            return True
        except:
            return False

    def wait_for_ajax(self, timeout: float = None) -> bool:
        """
        等待AJAX请求完成

        Args:
            timeout: 超时时间

        Returns:
            是否成功
        """

        def condition():
            try:
                # 检查jQuery AJAX
                result = self.page.evaluate("""
                    () => {
                        if (window.jQuery) {
                            return jQuery.active === 0;
                        }
                        return true;
                    }
                """)
                return result
            except:
                return True  # 如果没有jQuery，认为已完成

        return self.wait_for(condition, timeout)

    def wait_for_animation(self, selector: str, by: str = "css",
                           timeout: float = None) -> bool:
        """
        等待动画完成

        Args:
            selector: 选择器
            by: 定位方式
            timeout: 超时时间

        Returns:
            是否成功
        """

        def condition():
            try:
                element = self._get_element(selector, by)
                if not element:
                    return False

                # 检查是否在动画中
                is_animating = self.page.evaluate("""
                    (element) => {
                        const style = window.getComputedStyle(element);
                        return style.animationName !== 'none' || 
                               style.transitionProperty !== 'none';
                    }
                """, element)

                return not is_animating
            except:
                return True  # 如果出错，认为动画已完成

        return self.wait_for(condition, timeout)

    def wait_for_value(self, selector: str, value: str, by: str = "css",
                       timeout: float = None) -> bool:
        """
        等待元素值变化

        Args:
            selector: 选择器
            value: 期望的值
            by: 定位方式
            timeout: 超时时间

        Returns:
            是否成功
        """

        def condition():
            try:
                element = self._get_element(selector, by)
                if not element:
                    return False

                current_value = element.input_value()
                return current_value == value
            except:
                return False

        return self.wait_for(condition, timeout)

    def wait_for_element_count(self, selector: str, count: int,
                               by: str = "css", timeout: float = None) -> bool:
        """
        等待元素数量

        Args:
            selector: 选择器
            count: 期望的数量
            by: 定位方式
            timeout: 超时时间

        Returns:
            是否成功
        """

        def condition():
            try:
                if by == "xpath":
                    locator = self.page.locator(f"xpath={selector}")
                else:
                    locator = self.page.locator(selector)

                return locator.count() == count
            except:
                return False

        return self.wait_for(condition, timeout)

    def wait_for_dialog(self, timeout: float = None) -> bool:
        """
        等待弹窗出现

        Args:
            timeout: 超时时间

        Returns:
            是否成功
        """

        def condition():
            try:
                dialogs = self.page.locator(".el-dialog:visible, .el-drawer:visible").all()
                return len(dialogs) > 0
            except:
                return False

        return self.wait_for(condition, timeout)

    def wait_for_notification(self, timeout: float = None,
                              notification_type: str = None) -> bool:
        """
        等待通知消息

        Args:
            timeout: 超时时间
            notification_type: 通知类型（success, error, warning, info）

        Returns:
            是否成功
        """

        def condition():
            try:
                selector = ".el-notification, .el-message"
                if notification_type:
                    selector += f".el-notification--{notification_type}, .el-message--{notification_type}"

                notifications = self.page.locator(selector).all()
                for notification in notifications:
                    if notification.is_visible():
                        return True
                return False
            except:
                return False

        return self.wait_for(condition, timeout)

    # ================= 辅助方法 =================

    def _get_element(self, selector: str, by: str = "css") -> Optional[Locator]:
        """获取元素"""
        try:
            if by == "xpath":
                return self.page.locator(f"xpath={selector}").first
            else:
                return self.page.locator(selector).first
        except:
            return None

    def custom_wait(self, condition_func: Callable[[], bool],
                    description: str = "自定义条件",
                    timeout: float = None,
                    **kwargs) -> bool:
        """
        自定义等待

        Args:
            condition_func: 条件函数
            description: 条件描述
            timeout: 超时时间
            **kwargs: 等待参数

        Returns:
            是否成功
        """
        logger.debug(f"开始等待: {description}")
        result = self.wait_for(condition_func, timeout, **kwargs)

        if result:
            logger.debug(f"等待成功: {description}")
        else:
            logger.warning(f"等待失败: {description}")

        return result

    def wait_with_retry(self, operation: Callable[[], bool],
                        max_retries: int = 3,
                        delay: float = 1.0,
                        backoff: float = 1.5) -> bool:
        """
        带重试的等待

        Args:
            operation: 操作函数
            max_retries: 最大重试次数
            delay: 初始延迟
            backoff: 退避系数

        Returns:
            是否成功
        """
        for attempt in range(max_retries):
            try:
                if operation():
                    return True
            except Exception as e:
                logger.debug(f"第 {attempt + 1} 次尝试失败: {e}")

            if attempt < max_retries - 1:
                wait_time = delay * (backoff ** attempt)
                time.sleep(wait_time)

        return False


# 创建等待管理器的快捷函数
def create_wait_manager(page: Page) -> WaitManager:
    """
    创建等待管理器

    Args:
        page: Playwright 页面对象

    Returns:
        等待管理器实例
    """
    return WaitManager(page)


# 快捷函数
def wait_for_condition(page: Page, condition: Callable[[], bool],
                       timeout: float = None, **kwargs) -> bool:
    """
    等待条件成立（快捷函数）

    Args:
        page: Playwright 页面对象
        condition: 条件函数
        timeout: 超时时间
        **kwargs: 等待参数

    Returns:
        是否成功
    """
    manager = WaitManager(page)
    return manager.wait_for(condition, timeout, **kwargs)


def wait_for_element(page: Page, selector: str, by: str = "css",
                     timeout: float = None, state: str = "visible") -> bool:
    """
    等待元素（快捷函数）

    Args:
        page: Playwright 页面对象
        selector: 选择器
        by: 定位方式
        timeout: 超时时间
        state: 元素状态

    Returns:
        是否成功
    """
    manager = WaitManager(page)
    return manager.wait_for_element(selector, by, timeout, state)


if __name__ == "__main__":
    # 测试等待策略
    from utils.browser.browser_manager import SyncBrowserManager

    print("测试等待策略...")
    with SyncBrowserManager(headless=True) as manager:
        page = manager.new_page()
        wait_manager = WaitManager(page)

        # 导航到测试页面
        page.goto("https://www.baidu.com")

        # 测试等待元素
        success = wait_manager.wait_for_element("#kw", timeout=5)
        print(f"等待输入框: {'成功' if success else '失败'}")

        # 测试等待文本
        success = wait_manager.wait_for_text("百度一下", timeout=5)
        print(f"等待文本: {'成功' if success else '失败'}")


        # 测试自定义等待
        def custom_condition():
            return "baidu" in page.url.lower()


        success = wait_manager.custom_wait(
            custom_condition,
            description="URL包含baidu",
            timeout=5,
            strategy=WaitStrategy.EXPONENTIAL
        )
        print(f"自定义等待: {'成功' if success else '失败'}")

        print("测试完成")