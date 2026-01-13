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
from typing import Optional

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
        """是否为 Element Plus。"""
        return self.page.locator(".el-overlay-dialog, .el-message-box").count() > 0

    def has_loading_mask(self) -> bool:
        """是否存在 loading mask。"""
        return self.page.locator(".el-loading-mask, .vxe-loading, .ant-spin").count() > 0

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
        selectors = [
            ".query-panel",
            ".search-panel",
            ".search-form",
            ".query-form",
            ".el-form",
        ]
        for selector in selectors:
            loc = self.page.locator(selector)
            if loc.count() > 0 and loc.first.is_visible():
                return loc.first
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
