"""
浏览器驱动助手 - 提供浏览器操作的辅助功能
"""
import time
import json
from typing import Optional, Dict, Any, List, Union
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import Page, Response, Request
from playwright.async_api import Page as AsyncPage

from config.settings import settings
from utils.logger import get_logger

logger = get_logger("DriverHelper")


class DriverHelper:
    """浏览器驱动助手"""

    def __init__(self, page: Page):
        """
        初始化驱动助手

        Args:
            page: Playwright 页面对象
        """
        self.page = page
        self._network_requests = []
        self._network_responses = []

    # ================= 页面导航相关 =================

    def goto(self, url: str, wait_until: str = "networkidle", timeout: int = None):
        """
        导航到指定URL

        Args:
            url: 目标URL
            wait_until: 等待条件
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["timeout"]

        logger.info(f"导航到: {url}")
        self.page.goto(url, wait_until=wait_until, timeout=timeout)

        # 等待页面完全加载
        self.page.wait_for_load_state("networkidle")
        logger.info("页面加载完成")

    def reload(self, wait_until: str = "networkidle"):
        """重新加载页面"""
        logger.info("重新加载页面")
        self.page.reload(wait_until=wait_until)
        self.page.wait_for_load_state("networkidle")

    def go_back(self):
        """后退"""
        logger.info("页面后退")
        self.page.go_back()
        self.page.wait_for_load_state("networkidle")

    def go_forward(self):
        """前进"""
        logger.info("页面前进")
        self.page.go_forward()
        self.page.wait_for_load_state("networkidle")

    def get_current_url(self) -> str:
        """获取当前URL"""
        return self.page.url

    def get_title(self) -> str:
        """获取页面标题"""
        return self.page.title()

    # ================= 页面操作相关 =================

    def wait_for_element(self, selector: str, timeout: int = None, state: str = "visible"):
        """
        等待元素出现

        Args:
            selector: 选择器
            timeout: 超时时间
            state: 元素状态
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.wait_for_selector(selector, state=state, timeout=timeout)

    def wait_for_text(self, text: str, timeout: int = None):
        """
        等待文本出现

        Args:
            text: 文本内容
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.wait_for_selector(f"text={text}", timeout=timeout)

    def wait_for_url(self, url_pattern: str, timeout: int = None):
        """
        等待URL匹配模式

        Args:
            url_pattern: URL模式（支持正则）
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.wait_for_url(url_pattern, timeout=timeout)

    def scroll_to_element(self, selector: str):
        """
        滚动到元素

        Args:
            selector: 选择器
        """
        element = self.page.locator(selector).first
        element.scroll_into_view_if_needed()

    def scroll_to_bottom(self):
        """滚动到底部"""
        self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

    def scroll_to_top(self):
        """滚动到顶部"""
        self.page.evaluate("window.scrollTo(0, 0)")

    def scroll_by(self, x: int, y: int):
        """
        滚动指定距离

        Args:
            x: 水平滚动距离
            y: 垂直滚动距离
        """
        self.page.evaluate(f"window.scrollBy({x}, {y})")

    # ================= 元素操作相关 =================

    def click(self, selector: str, timeout: int = None):
        """
        点击元素

        Args:
            selector: 选择器
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.click(selector, timeout=timeout)

    def double_click(self, selector: str, timeout: int = None):
        """
        双击元素

        Args:
            selector: 选择器
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.dblclick(selector, timeout=timeout)

    def right_click(self, selector: str, timeout: int = None):
        """
        右键点击元素

        Args:
            selector: 选择器
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.click(selector, button="right", timeout=timeout)

    def hover(self, selector: str, timeout: int = None):
        """
        鼠标悬停

        Args:
            selector: 选择器
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.hover(selector, timeout=timeout)

    def fill(self, selector: str, text: str, timeout: int = None):
        """
        填充文本

        Args:
            selector: 选择器
            text: 文本内容
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.fill(selector, text, timeout=timeout)

    def type(self, selector: str, text: str, delay: int = 100, timeout: int = None):
        """
        模拟打字输入

        Args:
            selector: 选择器
            text: 文本内容
            delay: 延迟时间（毫秒）
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.type(selector, text, delay=delay, timeout=timeout)

    def clear(self, selector: str, timeout: int = None):
        """
        清空输入框

        Args:
            selector: 选择器
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.fill(selector, "", timeout=timeout)

    def select_option(self, selector: str, value: str, timeout: int = None):
        """
        选择下拉选项

        Args:
            selector: 选择器
            value: 选项值
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.select_option(selector, value=value, timeout=timeout)

    def check(self, selector: str, timeout: int = None):
        """
        勾选复选框

        Args:
            selector: 选择器
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.check(selector, timeout=timeout)

    def uncheck(self, selector: str, timeout: int = None):
        """
        取消勾选复选框

        Args:
            selector: 选择器
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        self.page.uncheck(selector, timeout=timeout)

    def get_text(self, selector: str, timeout: int = None) -> str:
        """
        获取元素文本

        Args:
            selector: 选择器
            timeout: 超时时间

        Returns:
            元素文本
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        return self.page.inner_text(selector, timeout=timeout)

    def get_value(self, selector: str, timeout: int = None) -> str:
        """
        获取输入框值

        Args:
            selector: 选择器
            timeout: 超时时间

        Returns:
            输入框值
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        return self.page.input_value(selector, timeout=timeout)

    def get_attribute(self, selector: str, attribute: str, timeout: int = None) -> str:
        """
        获取元素属性

        Args:
            selector: 选择器
            attribute: 属性名
            timeout: 超时时间

        Returns:
            属性值
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        return self.page.get_attribute(selector, attribute, timeout=timeout)

    def is_visible(self, selector: str, timeout: int = None) -> bool:
        """
        检查元素是否可见

        Args:
            selector: 选择器
            timeout: 超时时间

        Returns:
            是否可见
        """
        try:
            timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
            self.page.wait_for_selector(selector, state="visible", timeout=timeout)
            return True
        except:
            return False

    def is_enabled(self, selector: str, timeout: int = None) -> bool:
        """
        检查元素是否可用

        Args:
            selector: 选择器
            timeout: 超时时间

        Returns:
            是否可用
        """
        try:
            element = self.page.locator(selector).first
            return element.is_enabled(timeout=timeout or settings.TEST_CONFIG["wait_timeout"])
        except:
            return False

    def is_checked(self, selector: str, timeout: int = None) -> bool:
        """
        检查复选框是否选中

        Args:
            selector: 选择器
            timeout: 超时时间

        Returns:
            是否选中
        """
        try:
            element = self.page.locator(selector).first
            return element.is_checked(timeout=timeout or settings.TEST_CONFIG["wait_timeout"])
        except:
            return False

    # ================= JavaScript 相关 =================

    def execute_script(self, script: str, *args):
        """
        执行 JavaScript 脚本

        Args:
            script: JavaScript 代码
            *args: 参数

        Returns:
            执行结果
        """
        return self.page.evaluate(script, *args)

    def inject_script(self, script: str):
        """
        注入 JavaScript 脚本

        Args:
            script: JavaScript 代码
        """
        self.page.add_script_tag(content=script)

    def get_local_storage(self, key: str = None):
        """
        获取 localStorage

        Args:
            key: 键名，None 表示获取全部

        Returns:
            localStorage 值
        """
        if key:
            return self.page.evaluate(f"localStorage.getItem('{key}')")
        else:
            return self.page.evaluate(
                "Object.keys(localStorage).reduce((obj, key) => ({...obj, [key]: localStorage.getItem(key)}), {})")

    def set_local_storage(self, key: str, value: str):
        """
        设置 localStorage

        Args:
            key: 键名
            value: 值
        """
        self.page.evaluate(f"localStorage.setItem('{key}', '{value}')")

    def clear_local_storage(self):
        """清空 localStorage"""
        self.page.evaluate("localStorage.clear()")

    def get_session_storage(self, key: str = None):
        """
        获取 sessionStorage

        Args:
            key: 键名，None 表示获取全部

        Returns:
            sessionStorage 值
        """
        if key:
            return self.page.evaluate(f"sessionStorage.getItem('{key}')")
        else:
            return self.page.evaluate(
                "Object.keys(sessionStorage).reduce((obj, key) => ({...obj, [key]: sessionStorage.getItem(key)}), {})")

    def set_session_storage(self, key: str, value: str):
        """
        设置 sessionStorage

        Args:
            key: 键名
            value: 值
        """
        self.page.evaluate(f"sessionStorage.setItem('{key}', '{value}')")

    def clear_session_storage(self):
        """清空 sessionStorage"""
        self.page.evaluate("sessionStorage.clear()")

    def get_cookies(self):
        """获取所有 cookies"""
        return self.page.context.cookies()

    def get_cookie(self, name: str):
        """
        获取指定 cookie

        Args:
            name: cookie 名称

        Returns:
            cookie 值
        """
        cookies = self.get_cookies()
        for cookie in cookies:
            if cookie["name"] == name:
                return cookie
        return None

    def set_cookie(self, cookie: Dict[str, Any]):
        """
        设置 cookie

        Args:
            cookie: cookie 字典
        """
        self.page.context.add_cookies([cookie])

    def clear_cookies(self):
        """清空 cookies"""
        self.page.context.clear_cookies()

    # ================= 网络请求相关 =================

    def start_recording_network(self):
        """开始记录网络请求"""
        self._network_requests = []
        self._network_responses = []

        def on_request(request):
            self._network_requests.append({
                "url": request.url,
                "method": request.method,
                "headers": request.headers,
                "post_data": request.post_data,
                "timestamp": time.time(),
            })

        def on_response(response):
            self._network_responses.append({
                "url": response.url,
                "status": response.status,
                "headers": response.headers,
                "timestamp": time.time(),
            })

        self.page.on("request", on_request)
        self.page.on("response", on_response)
        logger.info("开始记录网络请求")

    def stop_recording_network(self):
        """停止记录网络请求"""
        # 移除事件监听器
        self.page.remove_all_listeners("request")
        self.page.remove_all_listeners("response")
        logger.info("停止记录网络请求")

    def get_network_requests(self) -> List[Dict]:
        """获取网络请求记录"""
        return self._network_requests.copy()

    def get_network_responses(self) -> List[Dict]:
        """获取网络响应记录"""
        return self._network_responses.copy()

    def wait_for_request(self, url_pattern: str, timeout: int = None):
        """
        等待特定请求

        Args:
            url_pattern: URL 模式
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]

        def check_request():
            for request in self._network_requests:
                if url_pattern in request["url"]:
                    return True
            return False

        start_time = time.time()
        while time.time() - start_time < timeout / 1000:
            if check_request():
                return True
            time.sleep(0.1)

        return False

    def wait_for_response(self, url_pattern: str, timeout: int = None):
        """
        等待特定响应

        Args:
            url_pattern: URL 模式
            timeout: 超时时间
        """
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]

        def check_response():
            for response in self._network_responses:
                if url_pattern in response["url"]:
                    return True
            return False

        start_time = time.time()
        while time.time() - start_time < timeout / 1000:
            if check_response():
                return True
            time.sleep(0.1)

        return False

    # ================= 文件操作相关 =================

    def upload_file(self, selector: str, file_path: Union[str, Path]):
        """
        上传文件

        Args:
            selector: 文件输入框选择器
            file_path: 文件路径
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        self.page.set_input_files(selector, str(file_path))
        logger.info(f"上传文件: {file_path}")

    def download_file(self, selector: str, download_path: Union[str, Path] = None):
        """
        下载文件

        Args:
            selector: 触发下载的元素选择器
            download_path: 下载路径，None 表示使用默认下载路径

        Returns:
            下载的文件路径
        """
        if download_path:
            download_path = Path(download_path)
            download_path.parent.mkdir(parents=True, exist_ok=True)

        # 等待下载开始
        with self.page.expect_download() as download_info:
            self.page.click(selector)

        download = download_info.value

        # 保存文件
        if download_path:
            save_path = download_path
        else:
            save_path = Path(settings.DATA_DIR) / "downloads" / download.suggested_filename

        download.save_as(str(save_path))
        logger.info(f"文件已下载: {save_path}")
        return save_path

    # ================= 页面信息相关 =================

    def get_page_source(self) -> str:
        """获取页面源代码"""
        return self.page.content()

    def get_viewport_size(self) -> Dict[str, int]:
        """获取视口大小"""
        return {
            "width": self.page.viewport_size["width"],
            "height": self.page.viewport_size["height"],
        }

    def set_viewport_size(self, width: int, height: int):
        """
        设置视口大小

        Args:
            width: 宽度
            height: 高度
        """
        self.page.set_viewport_size({"width": width, "height": height})

    def take_screenshot(self, name: str = None, full_page: bool = False) -> Path:
        """
        截图

        Args:
            name: 截图文件名
            full_page: 是否截取完整页面

        Returns:
            截图文件路径
        """
        from utils.browser.browser_manager import SyncBrowserManager

        manager = SyncBrowserManager()
        return manager.take_screenshot(self.page, name, full_page)

    def take_element_screenshot(self, selector: str, name: str = None) -> Path:
        """
        元素截图

        Args:
            selector: 元素选择器
            name: 截图文件名

        Returns:
            截图文件路径
        """
        element = self.page.locator(selector).first

        screenshot_dir = settings.SCREENSHOTS_DIR
        screenshot_dir.mkdir(parents=True, exist_ok=True)

        if name is None:
            import time
            name = f"element_{int(time.time())}.png"

        screenshot_path = screenshot_dir / name
        element.screenshot(path=str(screenshot_path))

        logger.info(f"元素截图已保存: {screenshot_path}")
        return screenshot_path


class AsyncDriverHelper:
    """异步浏览器驱动助手"""

    def __init__(self, page: AsyncPage):
        """
        初始化异步驱动助手

        Args:
            page: Playwright 异步页面对象
        """
        self.page = page

    async def goto(self, url: str, wait_until: str = "networkidle", timeout: int = None):
        """异步导航到指定URL"""
        timeout = timeout or settings.TEST_CONFIG["timeout"]

        logger.info(f"导航到: {url}")
        await self.page.goto(url, wait_until=wait_until, timeout=timeout)
        await self.page.wait_for_load_state("networkidle")
        logger.info("页面加载完成")

    async def click(self, selector: str, timeout: int = None):
        """异步点击元素"""
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        await self.page.click(selector, timeout=timeout)

    async def fill(self, selector: str, text: str, timeout: int = None):
        """异步填充文本"""
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        await self.page.fill(selector, text, timeout=timeout)

    async def get_text(self, selector: str, timeout: int = None) -> str:
        """异步获取元素文本"""
        timeout = timeout or settings.TEST_CONFIG["wait_timeout"]
        return await self.page.inner_text(selector, timeout=timeout)


# 创建助手实例的快捷函数
def create_driver_helper(page) -> DriverHelper:
    """
    创建驱动助手

    Args:
        page: Playwright 页面对象

    Returns:
        驱动助手实例
    """
    return DriverHelper(page)


def create_async_driver_helper(page) -> AsyncDriverHelper:
    """
    创建异步驱动助手

    Args:
        page: Playwright 异步页面对象

    Returns:
        异步驱动助手实例
    """
    return AsyncDriverHelper(page)


if __name__ == "__main__":
    # 测试驱动助手
    from utils.browser.browser_manager import SyncBrowserManager

    print("测试驱动助手...")
    with SyncBrowserManager(headless=True) as manager:
        page = manager.new_page()
        helper = DriverHelper(page)

        # 导航
        helper.goto("https://www.baidu.com")
        print(f"当前URL: {helper.get_current_url()}")
        print(f"页面标题: {helper.get_title()}")

        # 操作元素
        helper.fill("#kw", "自动化测试")
        helper.click("#su")

        # 等待结果
        helper.wait_for_text("百度为您找到相关结果")

        # 截图
        helper.take_screenshot("test_helper.png")

        print("测试完成")