"""
模块职责:
    CapabilityProbe 负责集中探测组件差异（vxe/非vxe、Element UI/Element Plus、表单布局等）。

典型使用方式:
    probe = CapabilityProbe(page)
    if probe.is_vxe_table(): ...

常见失败原因与排查:
    - 页面渲染未完成导致探测结果不准确
    - 组件样式被自定义覆盖
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from playwright.sync_api import Locator, Page

from utils.logger import get_logger

logger = get_logger("CapabilityProbe")


@dataclass(frozen=True)
class FormLayoutMeta:
    """表单布局元信息。"""

    label_position: str = "left"
    label_width: Optional[int] = None
    required_mark: str = "*"


class CapabilityProbe:
    """
    运行时能力探测中心。

    只负责差异检测，不包含业务逻辑。
    """

    def __init__(self, page: Page) -> None:
        """
        初始化探测器。

        Args:
            page: Playwright Page 实例。
        """
        self.page = page

    def is_vxe_table(self) -> bool:
        """是否为 vxe-table。"""
        return self.page.locator(".vxe-table").count() > 0

    def is_element_plus(self) -> bool:
        """
        是否为 Element Plus。

        说明:
            - 优先使用全局 CSS 变量判断，避免依赖弹窗时序。
            - 若无法读取变量，则回退到常见结构特征（可能存在误判风险）。
        """
        try:
            has_var = self.page.evaluate(
                "() => Boolean(getComputedStyle(document.documentElement)"
                ".getPropertyValue('--el-color-primary'))"
            )
        except Exception:
            has_var = False
        if has_var:
            return True
        return self.page.locator(".el-overlay, .el-overlay-dialog, .el-popper").count() > 0

    def has_loading_mask(self) -> bool:
        """是否存在 loading mask。"""
        return self.page.locator(".el-loading-mask, .vxe-loading, .ant-spin").count() > 0

    def is_ant_design(self) -> bool:
        """
        判断当前页面是否存在 Ant Design 组件。

        Args:
            无。

        Returns:
            True/False。

        Raises:
            无显式异常。

        示例:
            if probe.is_ant_design():
                ...

        排查点:
            - 页面使用自定义样式导致类名被覆盖
            - Ant 组件按需加载未渲染到 DOM
        """
        return self.page.locator(".ant-select, .ant-table, .ant-form, .ant-modal").count() > 0

    def select_dropdown_selector(self) -> str:
        """
        获取 Select 下拉面板选择器。

        Args:
            无。

        Returns:
            选择器字符串。

        Raises:
            无显式异常。

        示例:
            panel = page.locator(probe.select_dropdown_selector())

        排查点:
            - 下拉面板为自定义渲染导致选择器不匹配
            - 面板未处于可见状态导致定位失败
        """
        return ".el-select-dropdown:visible, .ant-select-dropdown:visible"

    def tree_dropdown_selector(self) -> str:
        """
        获取 TreeSelect 下拉面板选择器。

        Args:
            无。

        Returns:
            选择器字符串。

        Raises:
            无显式异常。

        示例:
            panel = page.locator(probe.tree_dropdown_selector())

        排查点:
            - 组件面板未展开或被遮挡
            - 使用自定义树组件导致选择器不匹配
        """
        return (
            ".el-tree-select__popper:visible, .el-select-dropdown:visible, "
            ".ant-select-dropdown:visible"
        )

    def select_option_selector(self) -> str:
        """
        获取 Select 选项选择器。

        Args:
            无。

        Returns:
            选择器字符串。

        Raises:
            无显式异常。

        示例:
            options = panel.locator(probe.select_option_selector())

        排查点:
            - 选项通过自定义 slot 渲染导致类名变化
            - 虚拟列表内选项不在可视区域
        """
        return ".el-select-dropdown__item, .ant-select-item-option, .ant-select-item-option-content"

    def select_search_input_selector(self) -> str:
        """
        获取 Select 搜索输入框选择器。

        Args:
            无。

        Returns:
            选择器字符串。

        Raises:
            无显式异常。

        示例:
            input_box = content.locator(probe.select_search_input_selector())

        排查点:
            - 组件禁止搜索导致输入框不存在
            - 输入框被隐藏在 trigger 内部
        """
        return (
            "input[role='combobox'], input[aria-autocomplete], "
            ".el-select input, .ant-select-selection-search-input"
        )

    def select_clear_selector(self) -> str:
        """
        获取 Select 清除按钮选择器。

        Args:
            无。

        Returns:
            选择器字符串。

        Raises:
            无显式异常。

        示例:
            clear_btn = content.locator(probe.select_clear_selector())

        排查点:
            - 组件未开启可清除配置（clearable）
            - 清除按钮被自定义样式替换
        """
        return ".el-icon-circle-close, .el-icon-close, .ant-select-clear, .anticon-close-circle"

    def select_scroll_container_selector(self) -> str:
        """
        获取 Select 虚拟滚动容器选择器。

        Args:
            无。

        Returns:
            选择器字符串。

        Raises:
            无显式异常。

        示例:
            scroll_box = panel.locator(probe.select_scroll_container_selector())

        排查点:
            - 组件未启用虚拟滚动导致容器不存在
            - 容器高度为 0 造成无法滚动
        """
        return ".el-select-dropdown__wrap, .rc-virtual-list-holder, .rc-virtual-list"

    def upload_remove_selector(self) -> str:
        """
        获取上传列表删除按钮选择器。

        Args:
            无。

        Returns:
            选择器字符串。

        Raises:
            无显式异常。

        示例:
            remove_btns = content.locator(probe.upload_remove_selector())

        排查点:
            - 上传列表未渲染
            - 删除按钮被权限隐藏
        """
        return (
            ".el-upload-list__item-delete, .el-upload-list__item .el-icon-close, "
            ".ant-upload-list-item-card-actions button, .ant-upload-list-item .anticon-delete"
        )

    def locate_table_root(self) -> Optional[Locator]:
        """
        定位表格根节点。

        Returns:
            Locator 或 None。
        """
        selectors = [
            ".vxe-table",
            ".el-table",
            ".ant-table",
            "table",
        ]
        for selector in selectors:
            loc = self.page.locator(selector)
            if loc.count() > 0:
                return loc
        return None

    def locate_query_panel_root(self) -> Optional[Locator]:
        """
        定位查询面板根节点。

        Returns:
            Locator 或 None。
        """
        def _has_query_buttons(container: Locator) -> bool:
            buttons = container.locator("button, .el-button, .ant-btn")
            keywords = ["查询", "搜索", "重置", "清空"]
            for keyword in keywords:
                if buttons.filter(has_text=keyword).count() > 0:
                    return True
            return False

        def _first_visible(locator: Locator) -> Optional[Locator]:
            if locator.count() == 0:
                return None
            for idx in range(locator.count()):
                candidate = locator.nth(idx)
                if candidate.is_visible():
                    return candidate
            return None

        semantic_selectors = [
            ".query-panel",
            ".search-panel",
            ".search-form",
            ".query-form",
        ]
        for selector in semantic_selectors:
            loc = _first_visible(self.page.locator(selector))
            if loc and _has_query_buttons(loc):
                return loc

        form_candidates = self.page.locator(".el-form, .ant-form, form")
        visible_forms: List[Locator] = []
        for idx in range(form_candidates.count()):
            form = form_candidates.nth(idx)
            if form.is_visible() and _has_query_buttons(form):
                visible_forms.append(form)

        if visible_forms:
            # 取最靠近页面顶部的查询表单，避免误识别正文表单。
            visible_forms.sort(key=lambda item: (item.bounding_box() or {}).get("y", 9999))
            return visible_forms[0]

        fallback_forms = self.page.locator(".el-form")
        fallback = _first_visible(fallback_forms)
        if fallback:
            box = fallback.bounding_box() or {}
            is_top_area = box.get("y", 9999) <= 300
            if _has_query_buttons(fallback) or is_top_area:
                return fallback
        return None

    def detect_form_layout(self) -> FormLayoutMeta:
        """
        探测表单布局元信息。

        Returns:
            FormLayoutMeta。
        """
        label_position = "left"
        if self.page.locator(".el-form--label-top").count() > 0:
            label_position = "top"
        label_width = None
        try:
            label = self.page.locator(".el-form-item__label").first
            if label.count() > 0:
                box = label.bounding_box()
                if box:
                    label_width = int(box.get("width", 0))
        except Exception:
            pass
        required_mark = "*" if self.page.locator(".is-required").count() > 0 else "*"
        return FormLayoutMeta(
            label_position=label_position,
            label_width=label_width,
            required_mark=required_mark,
        )
