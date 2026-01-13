"""
模块职责:
- 运行时探测组件差异与布局差异，集中管理页面能力判断。
- 避免在各工具类中散落 if/else 判断。

典型使用方式:
    probe = CapabilityProbe(page)
    if probe.is_vxe_table():
        ...

常见失败原因与排查:
- 页面尚未渲染导致探测不准确: 使用 Waiter.page_ready 后再调用。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from playwright.sync_api import Page, Locator

from utils.logger import get_logger

logger = get_logger("CapabilityProbe")


@dataclass
class FormLayoutMeta:
    """表单布局元信息。"""

    label_position: str
    label_width: Optional[str]
    required_marker: str


class CapabilityProbe:
    """集中式能力探测器：识别 UI 组件类型与布局特征。"""

    def __init__(self, page: Page) -> None:
        """
        初始化能力探测器。

        Args:
            page: Playwright 页面对象。

        Example:
            probe = CapabilityProbe(page)
            probe.is_element_plus()
        """
        self.page = page

    def is_vxe_table(self) -> bool:
        """判断是否使用 vxe-table 组件。"""
        return self.page.locator(".vxe-table").count() > 0

    def is_element_plus(self) -> bool:
        """判断是否使用 Element Plus 组件。"""
        return self.page.locator(".el-overlay").count() > 0

    def has_loading_mask(self) -> bool:
        """判断是否存在常见 loading mask。"""
        return self.page.locator(".el-loading-mask, .vxe-loading, .ant-spin").count() > 0

    def locate_table_root(self) -> Locator:
        """
        定位表格根节点。

        Returns:
            表格根节点 Locator。
        """
        if self.is_vxe_table():
            return self.page.locator(".vxe-table").first
        return self.page.locator(".el-table").first

    def locate_query_panel_root(self) -> Locator:
        """
        定位查询面板根节点。

        Returns:
            查询面板 Locator。
        """
        selectors = [
            ".query-panel",
            ".search-panel",
            ".el-form",
            ".vxe-form",
        ]
        for selector in selectors:
            locator = self.page.locator(selector)
            if locator.count() > 0:
                return locator.first
        return self.page.locator("body")

    def detect_form_layout(self) -> FormLayoutMeta:
        """
        探测表单布局信息。

        Returns:
            FormLayoutMeta，包括 label 位置、宽度与必填标识方式。
        """
        label_position = "left"
        label_width = None
        required_marker = "*"
        try:
            form = self.page.locator(".el-form, .vxe-form").first
            label = form.locator(".el-form-item__label, .vxe-form--item-title").first
            label_width = label.evaluate("(node) => window.getComputedStyle(node).width")
            if label.evaluate("(node) => window.getComputedStyle(node).textAlign") == "right":
                label_position = "right"
            if form.locator(".is-required").count() > 0:
                required_marker = "*"
        except Exception:
            logger.debug("表单布局探测失败，使用默认值")
        return FormLayoutMeta(label_position=label_position, label_width=label_width, required_marker=required_marker)


__all__ = ["CapabilityProbe", "FormLayoutMeta"]
