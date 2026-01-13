"""
模块职责:
- 表单语义中心：字段识别、控件类型判定、填充、取值、清空与字段元信息抽取。
- 内置控件适配器注册表，统一控件差异处理。

典型使用方式:
    form = FormUtils(page, finder, waiter, probe)
    dialog_root = finder.dialog("新增")
    form.fill(dialog_root, "名称", "示例")

常见失败原因与排查:
- label 无法匹配: 确认表单 label 文本是否包含空格/冒号。
- 控件类型误判: 调整适配器 detect 逻辑。
- 控件不可编辑: 检查 disabled 状态或权限配置。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol

from playwright.sync_api import Page, Locator

from utils.helpers import ActionFailedError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.ui.capability_probe import CapabilityProbe
from utils.element.element_finder import ElementFinder
from utils.ui.waiter import Waiter

logger = get_logger("FormUtils")


class ControlType(str, Enum):
    """表单控件类型。"""

    INPUT = "input"
    SELECT = "select"
    DATE_PICKER = "date_picker"
    DICT_SELECT = "dict_select"
    JSON_INPUT = "json_input"
    UNKNOWN = "unknown"


@dataclass
class FieldMeta:
    """字段元信息。"""

    label: str
    required: bool
    control_type: ControlType
    placeholder: Optional[str]
    options_hint: Optional[str]
    disabled: bool
    raw_selectors: Optional[Dict[str, str]] = None


class BaseControlAdapter(Protocol):
    """控件适配器协议：定义 detect/fill/get 的统一接口。"""

    control_type: ControlType

    def detect(self, content: Locator) -> bool:
        ...

    def fill(self, content: Locator, value: Any) -> Any:
        ...

    def get(self, content: Locator) -> Any:
        ...


class InputAdapter:
    """输入框适配器：识别 input/textarea 并填充。"""

    control_type = ControlType.INPUT

    def detect(self, content: Locator) -> bool:
        return content.locator("input, textarea").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        target = content.locator("input, textarea").first
        target.fill(str(value))
        return value

    def get(self, content: Locator) -> Any:
        target = content.locator("input, textarea").first
        return target.input_value()


class SelectAdapter:
    """下拉选择适配器：识别 Element/Ant Select 结构。"""

    control_type = ControlType.SELECT

    def detect(self, content: Locator) -> bool:
        return content.locator(".el-select, .ant-select").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        select = content.locator(".el-select, .ant-select").first
        select.click()
        option = content.page.locator(".el-select-dropdown__item, .ant-select-item").filter(has_text=str(value)).first
        option.click()
        return value

    def get(self, content: Locator) -> Any:
        select = content.locator(".el-select, .ant-select").first
        return select.inner_text().strip()


class DatePickerAdapter:
    """日期选择适配器：识别日期输入框并填充。"""

    control_type = ControlType.DATE_PICKER

    def detect(self, content: Locator) -> bool:
        return content.locator(".el-date-editor, .ant-picker").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        picker = content.locator(".el-date-editor input, .ant-picker-input input").first
        picker.fill(str(value))
        picker.press("Enter")
        return value

    def get(self, content: Locator) -> Any:
        picker = content.locator(".el-date-editor input, .ant-picker-input input").first
        return picker.input_value()


class DictSelectAdapter:
    """字典选择适配器：适配带有字典下拉标记的控件。"""

    control_type = ControlType.DICT_SELECT

    def detect(self, content: Locator) -> bool:
        return content.locator("[data-dict], .dict-select").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        trigger = content.locator("[data-dict], .dict-select").first
        trigger.click()
        option = content.page.locator(".el-select-dropdown__item, .dict-option").filter(has_text=str(value)).first
        option.click()
        return value

    def get(self, content: Locator) -> Any:
        trigger = content.locator("[data-dict], .dict-select").first
        return trigger.inner_text().strip()


class JsonInputAdapter:
    """JSON 输入适配器：适配多行 JSON 编辑控件。"""

    control_type = ControlType.JSON_INPUT

    def detect(self, content: Locator) -> bool:
        return content.locator("textarea.json-input, .json-editor").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        target = content.locator("textarea.json-input, .json-editor textarea").first
        target.fill(str(value))
        return value

    def get(self, content: Locator) -> Any:
        target = content.locator("textarea.json-input, .json-editor textarea").first
        return target.input_value()


class FormUtils:
    """表单语义中心：表单字段识别、填充与取值。"""

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: Waiter,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化表单工具。

        Args:
            page: Playwright 页面对象。
            finder: 定位中心。
            waiter: 等待中心。
            probe: 能力探测器。
            report: 报告上下文。

        Example:
            form = FormUtils(page, finder, waiter, probe)
        """
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.probe = probe
        self.report = report
        self._adapters: List[BaseControlAdapter] = [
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
            字段元信息列表。

        Example:
            fields = form.extract_fields(dialog_root)
        """
        fields: List[FieldMeta] = []
        form_items = root.locator(".el-form-item, .vxe-form--item")
        for item in form_items.all():
            label = self._get_label_text(item)
            if not label:
                continue
            content = self._get_content(item)
            control_type = self.detect_control(content)
            required = item.locator(".is-required, .required").count() > 0
            placeholder = self._extract_placeholder(content)
            disabled = content.locator("[disabled], .is-disabled").count() > 0
            meta = FieldMeta(
                label=label,
                required=required,
                control_type=control_type,
                placeholder=placeholder,
                options_hint=None,
                disabled=disabled,
                raw_selectors={"item": item.get_attribute("class") or ""},
            )
            fields.append(meta)
        if self.report:
            for meta in fields:
                self.report.add_field_action("extract", meta.label, meta.placeholder, meta.control_type.value, "ok")
        return fields

    def fill(self, root: Locator, label: str, value: Any, *, strict: bool = True) -> Any:
        """
        根据字段 label 填充值。

        Args:
            root: 表单根节点。
            label: 字段标签。
            value: 输入值。
            strict: 是否要求唯一匹配。

        Returns:
            实际填充值。

        Raises:
            ActionFailedError: 字段未找到或填充失败。

        Example:
            form.fill(dialog_root, "名称", "示例")
        """
        content = self._locate_field_content(root, label, strict=strict)
        control_type = self.detect_control(content)
        actual_value = self.fill_content(content, value, control_type=control_type)
        if self.report:
            self.report.add_field_action("fill", label, actual_value, control_type.value, "ok")
        return actual_value

    def get(self, root: Locator, label: str, *, strict: bool = True) -> Any:
        """
        获取字段值。

        Args:
            root: 表单根节点。
            label: 字段标签。
            strict: 是否要求唯一匹配。

        Returns:
            字段值。

        Example:
            current = form.get(dialog_root, "名称")
        """
        content = self._locate_field_content(root, label, strict=strict)
        control_type = self.detect_control(content)
        value = self._get_by_control(content, control_type)
        if self.report:
            self.report.add_field_action("get", label, value, control_type.value, "ok")
        return value

    def clear(self, root: Locator, label: str, *, strict: bool = True) -> None:
        """
        清空字段。

        Args:
            root: 表单根节点。
            label: 字段标签。
            strict: 是否要求唯一匹配。
        """
        content = self._locate_field_content(root, label, strict=strict)
        control_type = self.detect_control(content)
        if control_type == ControlType.INPUT:
            content.locator("input, textarea").first.fill("")
        else:
            self.fill_content(content, "", control_type=control_type)
        if self.report:
            self.report.add_field_action("clear", label, "", control_type.value, "ok")

    def validate_required(self, root: Locator) -> List[str]:
        """
        校验必填字段是否已填写。

        Args:
            root: 表单根节点。

        Returns:
            未填写的字段 label 列表。
        """
        missing: List[str] = []
        for meta in self.extract_fields(root):
            if meta.required:
                value = self.get(root, meta.label, strict=False)
                if value in (None, "", []):
                    missing.append(meta.label)
        return missing

    def detect_control(self, content: Locator) -> ControlType:
        """
        识别控件类型。

        Args:
            content: 字段内容区域。

        Returns:
            控件类型。
        """
        for adapter in self._adapters:
            if adapter.detect(content):
                return adapter.control_type
        return ControlType.UNKNOWN

    def fill_content(self, content: Locator, value: Any, control_type: Optional[ControlType] = None) -> Any:
        """
        根据控件类型填充内容。

        Args:
            content: 字段内容区域。
            value: 要填充的值。
            control_type: 控件类型（可选）。

        Returns:
            实际填充值。
        """
        control_type = control_type or self.detect_control(content)
        for adapter in self._adapters:
            if adapter.control_type == control_type:
                return adapter.fill(content, value)
        raise ActionFailedError(
            f"未知控件类型，无法填充: {control_type}",
            code="FORM_FILL_FAILED",
            context={
                "label": None,
                "selector": None,
                "root_hint": None,
                "count": content.count(),
                "is_visible": content.is_visible(),
                "is_enabled": content.is_enabled(),
                "bbox": content.bounding_box(),
                "computed_style": None,
                "page_url": self.page.url,
                "last_step": "form.fill_content",
            },
            url=self.page.url,
        )

    def _get_by_control(self, content: Locator, control_type: ControlType) -> Any:
        """根据控件类型读取内容。"""
        for adapter in self._adapters:
            if adapter.control_type == control_type:
                return adapter.get(content)
        return content.inner_text().strip()

    def _locate_field_content(self, root: Locator, label: str, strict: bool) -> Locator:
        """定位字段内容区域。"""
        form_items = root.locator(".el-form-item, .vxe-form--item")
        matches: List[Locator] = []
        for item in form_items.all():
            text = self._get_label_text(item)
            if text and label in text:
                matches.append(item)
        if not matches:
            raise ActionFailedError(
                f"未找到表单字段: {label}",
                code="FORM_FIELD_NOT_FOUND",
                context={
                    "label": label,
                    "selector": None,
                    "root_hint": str(root),
                    "count": 0,
                    "is_visible": root.is_visible(),
                    "is_enabled": root.is_enabled(),
                    "bbox": root.bounding_box(),
                    "computed_style": None,
                    "page_url": self.page.url,
                    "last_step": "form.locate_field",
                },
                url=self.page.url,
            )
        if strict and len(matches) > 1:
            raise ActionFailedError(
                f"字段匹配过多: {label}",
                code="FORM_FIELD_NOT_UNIQUE",
                context={
                    "label": label,
                    "selector": None,
                    "root_hint": str(root),
                    "count": len(matches),
                    "is_visible": root.is_visible(),
                    "is_enabled": root.is_enabled(),
                    "bbox": root.bounding_box(),
                    "computed_style": None,
                    "page_url": self.page.url,
                    "last_step": "form.locate_field",
                },
                url=self.page.url,
            )
        return self._get_content(matches[0])

    def _get_label_text(self, item: Locator) -> str:
        """获取表单项 label 文本。"""
        label = item.locator(".el-form-item__label, .vxe-form--item-title, label").first
        if label.count() == 0:
            return ""
        return label.inner_text().strip().rstrip(":：")

    def _get_content(self, item: Locator) -> Locator:
        """获取表单项内容区域。"""
        content = item.locator(".el-form-item__content, .vxe-form--item-content").first
        return content if content.count() else item

    def _extract_placeholder(self, content: Locator) -> Optional[str]:
        """提取 placeholder 文本。"""
        if content.locator("input[placeholder], textarea[placeholder]").count() > 0:
            return content.locator("input[placeholder], textarea[placeholder]").first.get_attribute("placeholder")
        return None


__all__ = ["FormUtils", "FieldMeta", "ControlType"]
