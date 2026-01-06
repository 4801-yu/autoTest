"""
元素操作工具 - 提供丰富的元素操作方法
"""
import time
from typing import Optional, Union, List, Dict, Any
from playwright.sync_api import Page, Locator, Mouse

from config.settings import settings
from utils.element.element_finder import ElementFinder
from utils.ui.form_utils import FormUtils
from utils.logger import get_logger

logger = get_logger("ElementActions")


class ElementActions:
    """元素操作工具类"""

    def __init__(self, page: Page, finder: Optional[ElementFinder] = None):
        """
        初始化元素操作工具

        Args:
            page: Playwright 页面对象
            finder: 元素查找器
        """
        self.page = page
        self.finder = finder or ElementFinder(page)
        self.mouse = page.mouse
        self.form_utils = FormUtils(self.page, self.finder)

    # ================= 基本操作 =================

    def click(self, selector: str, by: str = "css", **kwargs):
        """
        点击元素

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.click(**kwargs)
        logger.debug(f"点击元素: {selector}")

    def double_click(self, selector: str, by: str = "css", **kwargs):
        """
        双击元素

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.dblclick(**kwargs)
        logger.debug(f"双击元素: {selector}")

    def right_click(self, selector: str, by: str = "css", **kwargs):
        """
        右键点击元素

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.click(button="right", **kwargs)
        logger.debug(f"右键点击元素: {selector}")

    def hover(self, selector: str, by: str = "css", **kwargs):
        """
        鼠标悬停

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.hover(**kwargs)
        logger.debug(f"悬停元素: {selector}")

    def fill(self, selector: str, text: str, by: str = "css", **kwargs):
        """
        填充文本

        Args:
            selector: 选择器
            text: 文本内容
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.fill(text, **kwargs)
        logger.debug(f"填充文本: {selector} -> {text}")

    def type(self, selector: str, text: str, by: str = "css",
             delay: int = 100, **kwargs):
        """
        模拟打字输入

        Args:
            selector: 选择器
            text: 文本内容
            by: 定位方式
            delay: 延迟时间（毫秒）
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.type(text, delay=delay, **kwargs)
        logger.debug(f"输入文本: {selector} -> {text}")

    def clear(self, selector: str, by: str = "css", **kwargs):
        """
        清空输入框

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.fill("", **kwargs)
        logger.debug(f"清空输入框: {selector}")

    def select_option(self, selector: str, value: str, by: str = "css", **kwargs):
        """
        选择下拉选项

        Args:
            selector: 选择器
            value: 选项值
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.select_option(value=value, **kwargs)
        logger.debug(f"选择选项: {selector} -> {value}")

    def check(self, selector: str, by: str = "css", **kwargs):
        """
        勾选复选框

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.check(**kwargs)
        logger.debug(f"勾选复选框: {selector}")

    def uncheck(self, selector: str, by: str = "css", **kwargs):
        """
        取消勾选复选框

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.uncheck(**kwargs)
        logger.debug(f"取消勾选复选框: {selector}")

    # ================= 高级操作 =================

    def drag_and_drop(self, source_selector: str, target_selector: str,
                      source_by: str = "css", target_by: str = "css"):
        """
        拖放操作

        Args:
            source_selector: 源元素选择器
            target_selector: 目标元素选择器
            source_by: 源元素定位方式
            target_by: 目标元素定位方式
        """
        source = self.finder.find_one(source_selector, source_by)
        target = self.finder.find_one(target_selector, target_by)

        source.drag_to(target)
        logger.debug(f"拖放: {source_selector} -> {target_selector}")

    def upload_file(self, selector: str, file_path: str, by: str = "css", **kwargs):
        """
        上传文件

        Args:
            selector: 文件输入框选择器
            file_path: 文件路径
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.set_input_files(file_path, **kwargs)
        logger.debug(f"上传文件: {file_path}")

    def click_button(self, text: str, exact: bool = True) -> bool:
        """
        点击按钮（根据按钮文本）

        Args:
            text: 按钮文本
            exact: 是否精确匹配

        Returns:
            是否点击成功
        """
        locators = [
            self.page.get_by_role("button", name=text, exact=exact),
            self.page.locator(f"button:has-text('{text}')"),
            self.page.locator(f".el-button:has-text('{text}')"),
            self.page.locator(f"a:has-text('{text}')"),
        ]

        for locator in locators:
            try:
                if locator.count() > 0 and locator.first.is_visible():
                    locator.first.click()
                    logger.debug(f"点击按钮: {text}")
                    return True
            except Exception:
                continue

        logger.warning(f"未找到按钮: {text}")
        return False

    def fill_field_by_label(self, label: str, value: Any):
        """
        根据字段标签填充表单

        Args:
            label: 字段标签
            value: 填充值

        Returns:
            实际填充的值，失败返回 None
        """
        filled = self.form_utils.fill_form_by_labels({label: value})
        return filled.get(label)

    def scroll_into_view(self, selector: str, by: str = "css", **kwargs):
        """
        滚动元素到可见区域

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.scroll_into_view_if_needed(**kwargs)
        logger.debug(f"滚动到元素: {selector}")

    def focus(self, selector: str, by: str = "css", **kwargs):
        """
        聚焦元素

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.focus(**kwargs)
        logger.debug(f"聚焦元素: {selector}")

    def blur(self, selector: str, by: str = "css", **kwargs):
        """
        失焦元素

        Args:
            selector: 选择器
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)

        # 通过点击其他元素实现失焦
        self.page.evaluate("document.activeElement.blur()")
        logger.debug(f"失焦元素: {selector}")

    def press_key(self, selector: str, key: str, by: str = "css", **kwargs):
        """
        在元素上按下键盘按键

        Args:
            selector: 选择器
            key: 按键
            by: 定位方式
            **kwargs: 额外参数
        """
        element = self.finder.find_one(selector, by, **kwargs)
        element.press(key, **kwargs)
        logger.debug(f"按下按键: {selector} -> {key}")

    # ================= 元素状态操作 =================

    def enable_element(self, selector: str, by: str = "css"):
        """
        启用元素（通过 JavaScript）

        Args:
            selector: 选择器
            by: 定位方式
        """
        element = self.finder.find_one(selector, by)
        self.page.evaluate("(element) => { element.disabled = false; }", element)
        logger.debug(f"启用元素: {selector}")

    def disable_element(self, selector: str, by: str = "css"):
        """
        禁用元素（通过 JavaScript）

        Args:
            selector: 选择器
            by: 定位方式
        """
        element = self.finder.find_one(selector, by)
        self.page.evaluate("(element) => { element.disabled = true; }", element)
        logger.debug(f"禁用元素: {selector}")

    def show_element(self, selector: str, by: str = "css"):
        """
        显示元素（通过 JavaScript）

        Args:
            selector: 选择器
            by: 定位方式
        """
        element = self.finder.find_one(selector, by)
        self.page.evaluate("(element) => { element.style.display = 'block'; }", element)
        logger.debug(f"显示元素: {selector}")

    def hide_element(self, selector: str, by: str = "css"):
        """
        隐藏元素（通过 JavaScript）

        Args:
            selector: 选择器
            by: 定位方式
        """
        element = self.finder.find_one(selector, by)
        self.page.evaluate("(element) => { element.style.display = 'none'; }", element)
        logger.debug(f"隐藏元素: {selector}")

    # ================= 表单操作 =================

    def fill_form(self, form_data: Dict[str, str], form_container: str = None):
        """
        填充表单

        Args:
            form_data: 表单数据字典 {字段名: 值}
            form_container: 表单容器选择器
        """
        container = self.page
        if form_container:
            container = self.finder.find_one(form_container)

        for field_name, value in form_data.items():
            try:
                # 尝试多种方式查找字段
                field = self._find_form_field(container, field_name)
                if field:
                    field.fill(value)
                    logger.debug(f"填充表单字段: {field_name} -> {value}")
                else:
                    logger.warning(f"未找到表单字段: {field_name}")
            except Exception as e:
                logger.error(f"填充字段 {field_name} 失败: {e}")

    def _find_form_field(self, container, field_name: str) -> Optional[Locator]:
        """查找表单字段"""
        # 通过 label 查找
        try:
            form_items = container.locator(".el-form-item").all()
            for item in form_items:
                if not item.is_visible():
                    continue

                label_el = item.locator(".el-form-item__label").first
                if label_el.count() > 0:
                    label_text = label_el.inner_text().strip().rstrip(":：")
                    if label_text == field_name:
                        content = item.locator(".el-form-item__content").first
                        if content.count() > 0:
                            # 查找输入框
                            input_el = content.locator("input, textarea").first
                            if input_el.count() > 0:
                                return input_el
        except:
            pass

        # 通过 placeholder 查找
        try:
            input_el = container.locator(
                f"input[placeholder*='{field_name}'], textarea[placeholder*='{field_name}']").first
            if input_el.count() > 0:
                return input_el
        except:
            pass

        return None

    # ================= 表格操作 =================

    def get_table_data(self, table_selector: str = "table", by: str = "css") -> List[Dict[str, str]]:
        """
        获取表格数据

        Args:
            table_selector: 表格选择器
            by: 定位方式

        Returns:
            表格数据列表
        """
        table = self.finder.find_one(table_selector, by)
        data = []

        try:
            # 获取表头
            headers = []
            header_cells = table.locator("thead th, thead td").all()
            for cell in header_cells:
                if cell.is_visible():
                    header_text = cell.inner_text().strip()
                    if header_text:
                        headers.append(header_text)

            # 获取数据行
            rows = table.locator("tbody tr").all()
            for row in rows:
                if not row.is_visible():
                    continue

                row_data = {}
                cells = row.locator("td").all()

                for i, cell in enumerate(cells):
                    if cell.is_visible() and i < len(headers):
                        cell_text = cell.inner_text().strip()
                        row_data[headers[i]] = cell_text

                if row_data:
                    data.append(row_data)

        except Exception as e:
            logger.error(f"获取表格数据失败: {e}")

        return data

    def click_table_row(self, table_selector: str, row_index: int = 0, by: str = "css"):
        """
        点击表格行

        Args:
            table_selector: 表格选择器
            row_index: 行索引（从0开始）
            by: 定位方式
        """
        table = self.finder.find_one(table_selector, by)
        rows = table.locator("tbody tr").all()

        if 0 <= row_index < len(rows):
            rows[row_index].click()
            logger.debug(f"点击表格第 {row_index + 1} 行")
        else:
            logger.warning(f"表格行索引超出范围: {row_index}")

    def select_table_checkbox(self, table_selector: str, row_index: int = 0, by: str = "css"):
        """
        选择表格复选框

        Args:
            table_selector: 表格选择器
            row_index: 行索引（从0开始）
            by: 定位方式
        """
        table = self.finder.find_one(table_selector, by)
        rows = table.locator("tbody tr").all()

        if 0 <= row_index < len(rows):
            row = rows[row_index]
            checkbox = row.locator("input[type='checkbox']").first
            if checkbox.count() > 0:
                checkbox.check()
                logger.debug(f"选择表格第 {row_index + 1} 行复选框")
            else:
                logger.warning(f"第 {row_index + 1} 行没有复选框")
        else:
            logger.warning(f"表格行索引超出范围: {row_index}")

    # ================= 弹窗操作 =================

    def accept_dialog(self):
        """接受对话框（确定）"""
        self.page.once("dialog", lambda dialog: dialog.accept())
        logger.debug("接受对话框")

    def dismiss_dialog(self):
        """取消对话框"""
        self.page.once("dialog", lambda dialog: dialog.dismiss())
        logger.debug("取消对话框")

    def get_dialog_message(self) -> Optional[str]:
        """
        获取对话框消息

        Returns:
            对话框消息文本
        """
        message = None

        def handle_dialog(dialog):
            nonlocal message
            message = dialog.message
            dialog.dismiss()

        self.page.once("dialog", handle_dialog)
        return message

    # ================= 其他实用方法 =================

    def take_element_screenshot(self, selector: str, by: str = "css",
                                name: str = None) -> str:
        """
        元素截图

        Args:
            selector: 选择器
            by: 定位方式
            name: 截图文件名

        Returns:
            截图文件路径
        """
        element = self.finder.find_one(selector, by)

        screenshot_dir = settings.SCREENSHOTS_DIR
        screenshot_dir.mkdir(parents=True, exist_ok=True)

        if name is None:
            import time
            name = f"element_{int(time.time())}.png"

        screenshot_path = screenshot_dir / name
        element.screenshot(path=str(screenshot_path))

        logger.debug(f"元素截图: {screenshot_path}")
        return str(screenshot_path)

    def highlight_element(self, selector: str, by: str = "css",
                          color: str = "red", duration: float = 2.0):
        """
        高亮元素（用于调试）

        Args:
            selector: 选择器
            by: 定位方式
            color: 高亮颜色
            duration: 持续时间（秒）
        """
        element = self.finder.find_one(selector, by)

        # 保存原始样式
        original_style = self.page.evaluate("""
            (element) => {
                const original = {
                    border: element.style.border,
                    boxShadow: element.style.boxShadow
                };
                element.style.border = '3px solid %s';
                element.style.boxShadow = '0 0 10px %s';
                return original;
            }
        """ % (color, color), element)

        # 等待一段时间后恢复
        time.sleep(duration)

        # 恢复原始样式
        self.page.evaluate("""
            (element, original) => {
                element.style.border = original.border;
                element.style.boxShadow = original.boxShadow;
            }
        """, element, original_style)

        logger.debug(f"高亮元素: {selector}")


# 创建操作工具的快捷函数
def create_element_actions(page: Page, finder: Optional[ElementFinder] = None) -> ElementActions:
    """
    创建元素操作工具

    Args:
        page: Playwright 页面对象
        finder: 元素查找器

    Returns:
        元素操作工具实例
    """
    return ElementActions(page, finder)


if __name__ == "__main__":
    # 测试元素操作工具
    from utils.browser.browser_manager import SyncBrowserManager

    print("测试元素操作工具...")
    with SyncBrowserManager(headless=False) as manager:
        page = manager.new_page()
        actions = ElementActions(page)

        # 导航到测试页面
        page.goto("https://www.baidu.com")

        # 测试操作
        try:
            actions.fill("#kw", "自动化测试")
            actions.click("#su")
            actions.wait_for_timeout(2000)  # 等待搜索结果

            print("测试完成")

        except Exception as e:
            print(f"测试出错: {e}")
