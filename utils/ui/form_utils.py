"""
模块职责:
    FormUtils 是表单体系唯一入口，负责字段识别、控件类型判定、填充/取值/清空与字段元信息抽取。

典型使用方式:
    form = FormUtils(page, finder, waiter, probe, report)
    form.fill(dialog_root, "名称", "示例")

常见失败原因与排查:
    - label 与字段未正确绑定（检查表单 DOM 结构）
    - 控件类型识别失败（检查控件适配器）
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional
import re

from playwright.sync_api import Locator, Page

from utils.helpers import ElementNotFoundError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.waiter import Waiter
from utils.element.element_finder import ElementFinder

logger = get_logger("FormUtils")


class ControlType(str, Enum):
    """控件类型枚举。"""

    INPUT = "input"
    SELECT = "select"
    DATE_PICKER = "date_picker"
    DICT_SELECT = "dict_select"
    JSON_INPUT = "json_input"


@dataclass(frozen=True)
class FieldMeta:
    """字段元信息。"""

    label: str
    required: bool
    control_type: ControlType
    placeholder: str = ""
    options_hint: str = ""
    disabled: bool = False
    raw_selectors: Optional[Dict[str, str]] = None


class BaseControlAdapter:
    """控件适配器基类。"""

    control_type: ControlType = ControlType.INPUT

    def detect(self, content: Locator) -> bool:
        """判断控件是否匹配。"""
        raise NotImplementedError

    def fill(self, content: Locator, value: Any) -> Any:
        """填充控件并返回实际值。"""
        raise NotImplementedError

    def get(self, content: Locator) -> Any:
        """读取控件值。"""
        raise NotImplementedError

    def clear(self, content: Locator) -> None:
        """清空控件。"""
        content.fill("")

    def _latest_visible_panel(self, page: Page, selector: str, *, panel_type: str) -> Locator:
        """
        获取最新打开的可见下拉面板。

        Args:
            page: Playwright Page 实例。
            selector: 面板选择器（需包含 :visible 过滤）。
            panel_type: 面板类型标签，用于诊断。

        Returns:
            面板 Locator（单个）。

        Raises:
            ElementNotFoundError: 未找到可见面板。
        """
        panels = page.locator(selector)
        try:
            panels.first.wait_for(state="visible", timeout=1500)
        except Exception:
            pass
        if panels.count() == 0:
            raise ElementNotFoundError(
                "未找到可见下拉面板",
                code="DROPDOWN_PANEL_NOT_FOUND",
                context={"panel_type": panel_type, "selector": selector},
                url=page.url,
            )
        return panels.last


class InputAdapter(BaseControlAdapter):
    """输入框适配器：input/textarea。"""

    control_type = ControlType.INPUT

    def detect(self, content: Locator) -> bool:
        return content.locator("input, textarea").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        target = content.locator("input, textarea").first
        target.click()
        target.fill(str(value))
        return value

    def get(self, content: Locator) -> Any:
        target = content.locator("input, textarea").first
        return target.input_value()


class SelectAdapter(BaseControlAdapter):
    """下拉选择适配器：Element UI/Plus el-select。"""

    control_type = ControlType.SELECT

    def detect(self, content: Locator) -> bool:
        return content.locator(".el-select, .ant-select").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        trigger = content.locator(".el-select, .ant-select").first
        trigger.click()
        panel = self._latest_visible_panel(
            content.page,
            ".el-select-dropdown:visible, .ant-select-dropdown:visible",
            panel_type="select",
        )
        value_text = str(value)
        option = panel.locator(
            "xpath=.//li[contains(@class,'el-select-dropdown__item')][normalize-space()="
            f"'{value_text}']"
        )
        if option.count() == 0:
            option = panel.locator(
                "xpath=.//div[contains(@class,'ant-select-item-option')][normalize-space()="
                f"'{value_text}']"
            )
        if option.count() == 0:
            raise ElementNotFoundError(
                f"未找到下拉选项: {value_text}",
                code="SELECT_OPTION_NOT_FOUND",
                context={"value": value_text, "panel": "select"},
                url=content.page.url,
            )
        option.first.click()
        return value_text

    def get(self, content: Locator) -> Any:
        text = content.locator(
            ".el-select .el-select__selected-item, .ant-select-selection-item"
        ).first.text_content()
        return (text or "").strip()


class DatePickerAdapter(BaseControlAdapter):
    """日期控件适配器：el-date-editor。"""

    control_type = ControlType.DATE_PICKER

    def detect(self, content: Locator) -> bool:
        return content.locator(".el-date-editor").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        target = content.locator(".el-date-editor input").first
        target.click()
        target.fill(str(value))
        target.press("Enter")
        return value

    def get(self, content: Locator) -> Any:
        target = content.locator(".el-date-editor input").first
        return target.input_value()


class DictSelectAdapter(BaseControlAdapter):
    """字典选择适配器：el-cascader。"""

    control_type = ControlType.DICT_SELECT

    def detect(self, content: Locator) -> bool:
        return content.locator(".el-cascader").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        trigger = content.locator(".el-cascader").first
        trigger.click()
        panel = self._latest_visible_panel(
            content.page,
            ".el-cascader__dropdown:visible, .el-cascader-panel:visible",
            panel_type="cascader",
        )
        value_text = str(value)
        option = panel.locator(f"xpath=.//li[normalize-space()='{value_text}']")
        if option.count() == 0:
            raise ElementNotFoundError(
                f"未找到级联选项: {value_text}",
                code="CASCADER_OPTION_NOT_FOUND",
                context={"value": value_text, "panel": "cascader"},
                url=content.page.url,
            )
        option.first.click()
        return value_text

    def get(self, content: Locator) -> Any:
        label = content.locator(".el-cascader__label").first.text_content()
        return (label or "").strip()


class JsonInputAdapter(BaseControlAdapter):
    """JSON 输入适配器：textarea 或 contenteditable。"""

    control_type = ControlType.JSON_INPUT

    def detect(self, content: Locator) -> bool:
        return content.locator("textarea, [contenteditable='true']").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        target = content.locator("textarea, [contenteditable='true']").first
        target.click()
        target.fill(str(value))
        return value

    def get(self, content: Locator) -> Any:
        text_target = content.locator("input, textarea")
        if text_target.count() > 0:
            return text_target.first.input_value()
        editable = content.locator("[contenteditable='true']").first
        return (editable.evaluate("el => el.innerText") or "").strip()


class FormUtils:
    """
    表单操作中心。
    """

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: Waiter,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化 FormUtils。

        Args:
            page: Playwright Page 实例。
            finder: ElementFinder。
            waiter: Waiter。
            probe: CapabilityProbe。
            report: ReportContext。
        """
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.probe = probe
        self.report = report
        self._adapters = [
            InputAdapter(),
            SelectAdapter(),
            DatePickerAdapter(),
            DictSelectAdapter(),
            JsonInputAdapter(),
        ]

    def extract_fields(self, root: Locator) -> List[FieldMeta]:
        """
        抽取表单字段元信息。

        Args:
            root: 表单根节点。

        Returns:
            FieldMeta 列表。
        """
        fields: List[FieldMeta] = []
        items = root.locator(".el-form-item, .ant-form-item, .form-item")
        for i in range(items.count()):
            item = items.nth(i)
            label_raw = (
                item.locator(".el-form-item__label, .ant-form-item-label").text_content() or ""
            ).strip()
            label = self._normalize_label(label_raw)
            if not label:
                continue
            content = item.locator(".el-form-item__content, .ant-form-item-control, .form-item__content")
            required = item.locator(".is-required, .ant-form-item-required").count() > 0
            control_type = self.detect_control(content)
            placeholder = (
                content.locator("input, textarea").first.get_attribute("placeholder") or ""
            )
            disabled = content.locator("[disabled]").count() > 0
            fields.append(
                FieldMeta(
                    label=label,
                    required=required,
                    control_type=control_type,
                    placeholder=placeholder,
                    options_hint="",
                    disabled=disabled,
                    raw_selectors={"item_index": str(i)},
                )
            )
        if self.report:
            labels = [f.label for f in fields]
            self.report.add_step("form.extract_fields", {"labels": labels, "count": len(labels)})
        return fields

    def fill(self, root: Locator, label: str, value: Any, *, strict: bool = True) -> Any:
        """
        根据 label 填充字段。

        Args:
            root: 表单根节点。
            label: 字段标签。
            value: 填充值。
            strict: 是否严格匹配。

        Returns:
            实际填充值。
        """
        content = self._locate_content(root, label, strict=strict)
        control_type = self.detect_control(content)
        actual = self.fill_content(content, value, control_type=control_type)
        if self.report:
            self.report.add_field_action("fill", label, actual, control_type.value, "success")
        return actual

    def get(self, root: Locator, label: str, *, strict: bool = True) -> Any:
        """
        根据 label 获取字段值。

        Args:
            root: 表单根节点。
            label: 字段标签。
            strict: 是否严格匹配。

        Returns:
            字段值。
        """
        content = self._locate_content(root, label, strict=strict)
        control_type = self.detect_control(content)
        value = self._adapter(control_type).get(content)
        if self.report:
            self.report.add_field_action("get", label, value, control_type.value, "success")
        return value

    def clear(self, root: Locator, label: str, *, strict: bool = True) -> None:
        """
        清空字段。

        Args:
            root: 表单根节点。
            label: 字段标签。
            strict: 是否严格匹配。
        """
        content = self._locate_content(root, label, strict=strict)
        control_type = self.detect_control(content)
        self._adapter(control_type).clear(content)
        if self.report:
            self.report.add_field_action("clear", label, "", control_type.value, "success")

    def validate_required(self, root: Locator) -> List[str]:
        """
        校验必填字段并返回缺失 label 列表。

        Args:
            root: 表单根节点。

        Returns:
            缺失字段标签列表。
        """
        missing = []
        for field in self.extract_fields(root):
            if not field.required:
                continue
            value = self.get(root, field.label, strict=False)
            if value in ("", None):
                missing.append(field.label)
        return missing

    def detect_control(self, content: Locator) -> ControlType:
        """
        识别控件类型。

        Args:
            content: 字段内容区域。

        Returns:
            ControlType。
        """
        for adapter in self._adapters:
            if adapter.detect(content):
                return adapter.control_type
        return ControlType.INPUT

    def fill_content(
        self,
        content: Locator,
        value: Any,
        control_type: Optional[ControlType] = None,
    ) -> Any:
        """
        直接填充内容区域。

        Args:
            content: 控件内容区域。
            value: 填充值。
            control_type: 控件类型（可选）。

        Returns:
            实际填充值。
        """
        control_type = control_type or self.detect_control(content)
        return self._adapter(control_type).fill(content, value)

    def _adapter(self, control_type: ControlType) -> BaseControlAdapter:
        for adapter in self._adapters:
            if adapter.control_type == control_type:
                return adapter
        return self._adapters[0]

    def _locate_content(self, root: Locator, label: str, *, strict: bool) -> Locator:
        """
        定位字段内容区域。

        Args:
            root: 表单根节点。
            label: 字段标签。
            strict: 是否严格匹配。

        Returns:
            字段内容区域 Locator。

        Raises:
            ElementNotFoundError: 未找到字段。
        """
        items = root.locator(".el-form-item, .ant-form-item, .form-item")
        expected = self._normalize_label(label)
        for i in range(items.count()):
            item = items.nth(i)
            label_raw = (
                item.locator(".el-form-item__label, .ant-form-item-label").text_content() or ""
            ).strip()
            label_text = self._normalize_label(label_raw)
            if label_text == expected or (
                not strict and (expected in label_text or label_text in expected)
            ):
                return item.locator(".el-form-item__content, .ant-form-item-control, .form-item__content")
        error = ElementNotFoundError(
            f"未找到表单字段: {label}",
            code="FIELD_NOT_FOUND",
            context={"label": label, "root_hint": str(root), "last_step": "form.locate"},
            url=self.page.url,
        )
        if self.report:
            self.report.add_error(error)
        raise error

    def _normalize_label(self, text: str) -> str:
        """
        规范化标签文本，清理冒号与必填标记。

        Args:
            text: 原始文本。

        Returns:
            清理后的标签。
        """
        cleaned = " ".join(text.split())
        cleaned = re.sub(r"^[\\s*]+", "", cleaned)
        cleaned = cleaned.replace("*", "").strip()
        cleaned = re.sub(r"[\\s:：]+$", "", cleaned)
        return cleaned.strip()
