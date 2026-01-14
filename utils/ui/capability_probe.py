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
