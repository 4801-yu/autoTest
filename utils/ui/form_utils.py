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
from typing import Any, Dict, Iterable, List, Optional, Sequence
import time
import re

from playwright.sync_api import Locator, Page

from utils.helpers import ActionFailedError, ElementNotFoundError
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
    RADIO = "radio"
    CHECKBOX = "checkbox"
    SWITCH = "switch"
    NUMBER_INPUT = "number_input"
    UPLOAD = "upload"
    TREE_SELECT = "tree_select"
    REMOTE_SELECT = "remote_select"
    TABLE_SELECT = "table_select"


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

    def __init__(
        self,
        *,
        waiter: Waiter,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化控件适配器。

        Args:
            waiter: Waiter 实例，用于等待异步完成。
            probe: CapabilityProbe 实例，用于组件差异识别。
            report: ReportContext 实例，用于记录动作。

        Returns:
            None。

        Raises:
            无显式异常。

        示例:
            adapter = InputAdapter(waiter=waiter, probe=probe, report=report)

        排查点:
            - report 未注入导致步骤记录缺失
            - waiter/probe 为空导致适配能力下降
        """
        self.waiter = waiter
        self.probe = probe
        self.report = report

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

    def _report_step(self, name: str, data: Dict[str, Any]) -> None:
        if self.report:
            self.report.add_step(name, data)

    def _should_auto_first(self, value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, str) and value.strip() == "":
            return True
        return value == "__AUTO_FIRST__"

    def _should_auto_next(self, value: Any) -> bool:
        return isinstance(value, str) and value.strip() == "__AUTO_NEXT__"

    @staticmethod
    def _normalize_text(value: Any) -> str:
        if value is None:
            return ""
        text = " ".join(str(value).split()).strip()
        text = re.sub(r"[/.]", "-", text)
        return text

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
        current_value = self._normalize_text(self.get(content))
        trigger = content.locator(".el-select, .ant-select").first
        trigger.click()
        panel = self._latest_visible_panel(
            content.page,
            self.probe.select_dropdown_selector(),
            panel_type="select",
        )
        if self._should_auto_next(value):
            option = self._next_select_option(panel, current_value)
            option.click()
            selected = (option.text_content() or "").strip()
            self._report_step("form.select.auto_next", {"current": current_value, "selected": selected})
            return selected
        if self._should_auto_first(value):
            option = self._first_select_option(panel)
            if option is None:
                raise ElementNotFoundError(
                    "未找到可用下拉选项",
                    code="SELECT_OPTION_NOT_FOUND",
                    context={"value": value, "panel": "select"},
                    url=content.page.url,
                )
            option.click()
            selected = (option.text_content() or "").strip()
            self._report_step("form.select.auto_first", {"selected": selected})
            return selected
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

    def _first_select_option(self, panel: Locator) -> Optional[Locator]:
        self.waiter.until(
            lambda: panel.locator(
                ".el-select-dropdown__item, .ant-select-item-option"
            ).count()
            > 0,
            timeout_ms=8000,
            reason="等待下拉选项加载",
        )
        options = panel.locator(".el-select-dropdown__item:not(.is-disabled)")
        for idx in range(options.count()):
            option = options.nth(idx)
            if (option.text_content() or "").strip():
                return option
        options = panel.locator(".ant-select-item-option:not(.ant-select-item-option-disabled)")
        for idx in range(options.count()):
            option = options.nth(idx)
            if (option.text_content() or "").strip():
                return option
        return None

    def _next_select_option(self, panel: Locator, current_value: str) -> Locator:
        self.waiter.until(
            lambda: panel.locator(
                ".el-select-dropdown__item, .ant-select-item-option"
            ).count()
            > 0,
            timeout_ms=8000,
            reason="等待下拉选项加载",
        )
        current_norm = self._normalize_text(current_value)
        fallback = self._first_select_option(panel)
        options = panel.locator(".el-select-dropdown__item:not(.is-disabled)")
        for idx in range(options.count()):
            option = options.nth(idx)
            text = self._normalize_text(option.text_content())
            if text and text != current_norm:
                return option
        options = panel.locator(".ant-select-item-option:not(.ant-select-item-option-disabled)")
        for idx in range(options.count()):
            option = options.nth(idx)
            text = self._normalize_text(option.text_content())
            if text and text != current_norm:
                return option
        if fallback is not None:
            return fallback
        raise ElementNotFoundError(
            "未找到可用下拉选项",
            code="SELECT_OPTION_NOT_FOUND",
            context={"current": current_value, "mode": "auto_next"},
            url=panel.page.url,
        )


class DatePickerAdapter(BaseControlAdapter):
    """日期控件适配器：el-date-editor。"""

    control_type = ControlType.DATE_PICKER

    def detect(self, content: Locator) -> bool:
        return content.locator(
            ".el-date-editor, .el-time-picker, .el-date-editor--time, "
            ".ant-picker, .ant-time-picker"
        ).count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        target = content.locator(".el-date-editor input, .el-time-picker input, .ant-picker input").first
        target.click()
        target.fill(str(value))
        target.press("Enter")
        return value

    def get(self, content: Locator) -> Any:
        target = content.locator(".el-date-editor input, .el-time-picker input, .ant-picker input").first
        return target.input_value()


class DictSelectAdapter(BaseControlAdapter):
    """字典选择适配器：el-cascader。"""

    control_type = ControlType.DICT_SELECT

    def detect(self, content: Locator) -> bool:
        return content.locator(".el-cascader").count() > 0

    def fill(self, content: Locator, value: Any) -> Any:
        current_value = self._normalize_text(self.get(content))
        trigger = content.locator(".el-cascader").first
        trigger.click()
        panel = self._latest_visible_panel(
            content.page,
            ".el-cascader__dropdown:visible, .el-cascader-panel:visible",
            panel_type="cascader",
        )
        if self._should_auto_next(value):
            option = self._next_cascader_option(panel, current_value)
            option.click()
            selected = (option.text_content() or "").strip()
            self._report_step("form.cascader.auto_next", {"current": current_value, "selected": selected})
            return selected
        if self._should_auto_first(value):
            option = self._first_cascader_option(panel)
            if option is None:
                raise ElementNotFoundError(
                    "未找到可用级联选项",
                    code="CASCADER_OPTION_NOT_FOUND",
                    context={"value": value, "panel": "cascader"},
                    url=content.page.url,
                )
            option.click()
            selected = (option.text_content() or "").strip()
            self._report_step("form.cascader.auto_first", {"selected": selected})
            return selected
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

    def _first_cascader_option(self, panel: Locator) -> Optional[Locator]:
        self.waiter.until(
            lambda: panel.locator("li").count() > 0,
            timeout_ms=8000,
            reason="等待级联选项加载",
        )
        options = panel.locator("li")
        for idx in range(options.count()):
            option = options.nth(idx)
            class_name = (option.get_attribute("class") or "").lower()
            if "is-disabled" in class_name or "disabled" in class_name:
                continue
            text = (option.text_content() or "").strip()
            if text:
                return option
        return None

    def _next_cascader_option(self, panel: Locator, current_value: str) -> Locator:
        self.waiter.until(
            lambda: panel.locator("li").count() > 0,
            timeout_ms=8000,
            reason="等待级联选项加载",
        )
        current_norm = self._normalize_text(current_value)
        fallback = self._first_cascader_option(panel)
        options = panel.locator("li")
        for idx in range(options.count()):
            option = options.nth(idx)
            class_name = (option.get_attribute("class") or "").lower()
            if "is-disabled" in class_name or "disabled" in class_name:
                continue
            text = self._normalize_text(option.text_content())
            if text and text != current_norm:
                return option
        if fallback is not None:
            return fallback
        raise ElementNotFoundError(
            "未找到可用级联选项",
            code="CASCADER_OPTION_NOT_FOUND",
            context={"current": current_value, "mode": "auto_next"},
            url=panel.page.url,
        )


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


class RadioAdapter(BaseControlAdapter):
    """
    单选控件适配器（RadioGroup）。

    适配 DOM:
        - Element UI/Plus: .el-radio-group/.el-radio
        - Ant Design: .ant-radio-group/.ant-radio-wrapper
        - 原生: input[type=radio] 或 role=radio

    典型场景:
        - 单选按钮组按文本选择
        - 需要读取当前选项文本

    常见失败原因与排查:
        - 文本被包裹在自定义插槽导致取值为空
        - 选项不在当前字段容器内（检查 content 作用域）
        - 组件不支持取消选中（clear 为 no-op）
    """

    control_type = ControlType.RADIO

    def detect(self, content: Locator) -> bool:
        """
        判断是否为单选控件。

        Args:
            content: 字段内容区域。

        Returns:
            True/False。

        Raises:
            无显式异常。

        示例:
            if adapter.detect(content):
                ...

        排查点:
            - 组件未渲染完成导致计数为 0
            - 自定义样式覆盖类名导致检测失败
        """
        return (
            content.locator(".el-radio-group, .el-radio").count() > 0
            or content.locator(".ant-radio-group, .ant-radio").count() > 0
            or content.locator("input[type='radio'], [role='radio']").count() > 0
        )

    def fill(self, content: Locator, value: Any) -> Any:
        """
        按文本选择单选项。

        Args:
            content: 字段内容区域。
            value: 目标选项文本。

        Returns:
            实际填充值文本。

        Raises:
            ActionFailedError: 未找到对应选项。

        示例:
            adapter.fill(content, "启用")

        排查点:
            - 选项文本存在空格/换行导致匹配失败
            - content 作用域错误导致误选
        """
        if self._should_auto_next(value):
            current_value = self._normalize_text(self.get(content))
            options = self._option_locators(content)
            if options.count() == 0:
                error = ActionFailedError(
                    "未找到单选项",
                    code="RADIO_OPTION_NOT_FOUND",
                    context={"value": value, "control_type": self.control_type.value},
                    url=content.page.url,
                )
                if self.report:
                    self.report.add_error(error)
                raise error
            fallback = options.first
            for idx in range(options.count()):
                option = options.nth(idx)
                text = self._normalize_text(self._option_text(option))
                if text and text != current_value:
                    option.click()
                    self._report_step("form.radio.auto_next", {"current": current_value, "value": text})
                    return text
            fallback_text = self._option_text(fallback)
            fallback.click()
            self._report_step("form.radio.auto_next", {"current": current_value, "value": fallback_text, "fallback": True})
            return fallback_text

        if self._should_auto_first(value):
            options = self._option_locators(content)
            if options.count() == 0:
                error = ActionFailedError(
                    "未找到单选项",
                    code="RADIO_OPTION_NOT_FOUND",
                    context={"value": value, "control_type": self.control_type.value},
                    url=content.page.url,
                )
                if self.report:
                    self.report.add_error(error)
                raise error
            option = options.first
            value_text = self._option_text(option)
            option.click()
            self._report_step("form.radio.auto_first", {"value": value_text})
            return value_text

        value_text = str(value).strip()
        option = self._find_option(content, value_text)
        if option is None:
            error = ActionFailedError(
                f"未找到单选项: {value_text}",
                code="RADIO_OPTION_NOT_FOUND",
                context={"value": value_text, "control_type": self.control_type.value},
                url=content.page.url,
            )
            if self.report:
                self.report.add_error(error)
            raise error
        option.click()
        self._report_step("form.radio.fill", {"value": value_text})
        return value_text

    def get(self, content: Locator) -> Any:
        """
        获取当前选中项文本。

        Args:
            content: 字段内容区域。

        Returns:
            选中项文本或空字符串。

        Raises:
            无显式异常。

        示例:
            current = adapter.get(content)

        排查点:
            - 选项文本被隐藏导致读取为空
            - 选中状态未同步到 class/aria
        """
        selected = self._selected_options(content)
        if not selected:
            return ""
        return selected[0]

    def clear(self, content: Locator) -> None:
        """
        清空单选项（如支持取消）。

        Args:
            content: 字段内容区域。

        Returns:
            None。

        Raises:
            无显式异常。

        示例:
            adapter.clear(content)

        排查点:
            - 单选组件不支持取消，只能记录 noop
        """
        selected = self._selected_locators(content)
        if selected is None:
            self._report_step("form.radio.clear", {"result": "noop", "reason": "no_selection"})
            return
        if content.locator("[data-allow-unselect='true'], [data-allow-uncheck='true']").count() > 0:
            # 只有显式支持取消时才点击，避免误触导致选择变化。
            selected.click()
            self._report_step("form.radio.clear", {"result": "clicked"})
            return
        self._report_step(
            "form.radio.clear",
            {"result": "noop", "reason": "radio_does_not_support_unselect"},
        )

    def _find_option(self, content: Locator, value_text: str) -> Optional[Locator]:
        options = self._option_locators(content)
        for idx in range(options.count()):
            option = options.nth(idx)
            text = self._option_text(option)
            if text == value_text:
                return option
        return None

    def _selected_locators(self, content: Locator) -> Optional[Locator]:
        selected = content.locator(
            ".el-radio.is-checked, .ant-radio-wrapper-checked, [role='radio'][aria-checked='true']"
        )
        if selected.count() > 0:
            return selected.first
        checked_input = content.locator("input[type='radio']:checked")
        if checked_input.count() > 0:
            return checked_input.first.locator("xpath=ancestor::label[1]")
        return None

    def _selected_options(self, content: Locator) -> List[str]:
        selected_texts: List[str] = []
        selected = content.locator(
            ".el-radio.is-checked, .ant-radio-wrapper-checked, [role='radio'][aria-checked='true']"
        )
        for idx in range(selected.count()):
            selected_texts.append(self._option_text(selected.nth(idx)))
        checked = content.locator("input[type='radio']:checked")
        for idx in range(checked.count()):
            label = checked.nth(idx).locator("xpath=ancestor::label[1]")
            selected_texts.append(self._option_text(label))
        return [text for text in selected_texts if text]

    def _option_locators(self, content: Locator) -> Locator:
        return content.locator(
            ".el-radio, .ant-radio-wrapper, [role='radio'], label:has(input[type='radio'])"
        )

    def _option_text(self, option: Locator) -> str:
        text = option.locator(".el-radio__label, .ant-radio-label").first.text_content()
        if text:
            return text.strip()
        return (option.text_content() or "").strip()


class CheckboxAdapter(BaseControlAdapter):
    """
    多选控件适配器（CheckboxGroup）。

    适配 DOM:
        - Element UI/Plus: .el-checkbox-group/.el-checkbox
        - Ant Design: .ant-checkbox-group/.ant-checkbox-wrapper
        - 原生: input[type=checkbox]

    典型场景:
        - 多选项勾选/取消
        - 读取已选列表

    常见失败原因与排查:
        - 选项文本被隐藏或模板自定义
        - 控件处于禁用状态无法点击
        - 传入值与选项文本不一致
    """

    control_type = ControlType.CHECKBOX

    def detect(self, content: Locator) -> bool:
        """
        判断是否为多选控件。

        Args:
            content: 字段内容区域。

        Returns:
            True/False。

        Raises:
            无显式异常。

        示例:
            if adapter.detect(content):
                ...

        排查点:
            - 组件未渲染导致检测失败
        """
        return (
            content.locator(".el-checkbox-group, .el-checkbox").count() > 0
            or content.locator(".ant-checkbox-group, .ant-checkbox-wrapper").count() > 0
            or content.locator("input[type='checkbox']").count() > 0
        )

    def fill(self, content: Locator, value: Any) -> Any:
        """
        按文本批量勾选/取消勾选。

        Args:
            content: 字段内容区域。
            value: 单个值或列表/集合。

        Returns:
            实际选中值列表。

        Raises:
            ActionFailedError: 选项不存在。

        示例:
            adapter.fill(content, ["A", "B"])

        排查点:
            - 选项文本与传入值不一致
            - 选项被禁用无法点击
        """
        if self._should_auto_next(value):
            options = self._option_map(content)
            if not options:
                error = ActionFailedError(
                    "未找到多选项",
                    code="CHECKBOX_OPTION_NOT_FOUND",
                    context={"missing": [], "available": []},
                    url=content.page.url,
                )
                if self.report:
                    self.report.add_error(error)
                raise error
            current = self.get(content)
            current_values = current if isinstance(current, list) else ([current] if current else [])
            current_set = {self._normalize_text(val) for val in current_values if self._normalize_text(val)}
            for label, loc in options.items():
                norm_label = self._normalize_text(label)
                if norm_label not in current_set:
                    loc.click()
                    selected = self.get(content)
                    self._report_step("form.checkbox.auto_next", {"current": list(current_set)[:5], "selected": selected})
                    return selected if isinstance(selected, list) else [selected]
            # 所有项均已勾选时，取消首项以保证发生变化。
            first_label, first_loc = next(iter(options.items()))
            first_loc.click()
            selected = self.get(content)
            self._report_step("form.checkbox.auto_next", {"current": list(current_set)[:5], "selected": selected, "fallback": True})
            return selected if isinstance(selected, list) else [selected]

        if self._should_auto_first(value):
            options = self._option_map(content)
            if not options:
                error = ActionFailedError(
                    "未找到多选项",
                    code="CHECKBOX_OPTION_NOT_FOUND",
                    context={"missing": [], "available": []},
                    url=content.page.url,
                )
                if self.report:
                    self.report.add_error(error)
                raise error
            first_label = next(iter(options.keys()))
            options[first_label].click()
            self._report_step("form.checkbox.auto_first", {"value": first_label})
            return [first_label]

        target_values = self._normalize_values(value)
        options = self._option_map(content)
        missing = [val for val in target_values if val not in options]
        if missing:
            error = ActionFailedError(
                "部分多选项不存在",
                code="CHECKBOX_OPTION_NOT_FOUND",
                context={"missing": missing, "available": list(options.keys())[:10]},
                url=content.page.url,
            )
            if self.report:
                self.report.add_error(error)
            raise error
        for option_value, option_loc in options.items():
            should_check = option_value in target_values
            is_checked = self._is_checked(option_loc)
            if should_check != is_checked:
                # 仅当目标状态不一致时才点击，避免触发不必要的事件。
                option_loc.click()
        self._report_step(
            "form.checkbox.fill",
            {"values": list(target_values), "selected": self.get(content)},
        )
        return list(target_values)

    def get(self, content: Locator) -> Any:
        """
        获取已勾选项文本列表。

        Args:
            content: 字段内容区域。

        Returns:
            已选项列表。

        Raises:
            无显式异常。

        示例:
            adapter.get(content) -> ["A", "B"]

        排查点:
            - 选中状态未同步到 class/aria
        """
        selected: List[str] = []
        options = self._option_map(content)
        for value, option in options.items():
            if self._is_checked(option):
                selected.append(value)
        return selected

    def clear(self, content: Locator) -> None:
        """
        取消全部勾选。

        Args:
            content: 字段内容区域。

        Returns:
            None。

        Raises:
            无显式异常。

        示例:
            adapter.clear(content)

        排查点:
            - 选项被禁用导致无法取消
        """
        options = self._option_map(content)
        changed = False
        for option in options.values():
            if self._is_checked(option):
                option.click()
                changed = True
        if not changed:
            # 没有已勾选项时记录 noop，便于报告排查。
            self._report_step("form.checkbox.clear", {"result": "noop"})
            return
        self._report_step("form.checkbox.clear", {"result": "cleared"})

    def _normalize_values(self, value: Any) -> List[str]:
        if isinstance(value, (list, tuple, set)):
            return [str(item).strip() for item in value]
        return [str(value).strip()]

    def _option_map(self, content: Locator) -> Dict[str, Locator]:
        options = content.locator(
            ".el-checkbox, .ant-checkbox-wrapper, label:has(input[type='checkbox'])"
        )
        mapping: Dict[str, Locator] = {}
        for idx in range(options.count()):
            option = options.nth(idx)
            text = self._option_text(option)
            if text:
                mapping[text] = option
        return mapping

    def _option_text(self, option: Locator) -> str:
        text = option.locator(".el-checkbox__label").first.text_content()
        if text:
            return text.strip()
        return (option.text_content() or "").strip()

    def _is_checked(self, option: Locator) -> bool:
        if option.locator("input[type='checkbox']").count() > 0:
            return option.locator("input[type='checkbox']").first.is_checked()
        return option.locator(".is-checked, .ant-checkbox-checked").count() > 0


class SwitchAdapter(BaseControlAdapter):
    """
    开关控件适配器（Switch）。

    适配 DOM:
        - Element UI/Plus: .el-switch
        - Ant Design: .ant-switch
        - 原生: role=switch 或 input[type=checkbox]

    典型场景:
        - 布尔开关切换
        - 读取开关状态

    常见失败原因与排查:
        - 文本值无法识别为 bool
        - 控件为 disabled 导致点击无效
        - 开关状态通过自定义样式渲染未同步 aria-checked
    """

    control_type = ControlType.SWITCH

    def detect(self, content: Locator) -> bool:
        """
        判断是否为开关控件。

        Args:
            content: 字段内容区域。

        Returns:
            True/False。

        Raises:
            无显式异常。

        示例:
            if adapter.detect(content):
                ...

        排查点:
            - 自定义开关未使用标准 role/class
        """
        return (
            content.locator(".el-switch, .ant-switch").count() > 0
            or content.locator("[role='switch']").count() > 0
        )

    def fill(self, content: Locator, value: Any) -> Any:
        """
        设置开关状态。

        Args:
            content: 字段内容区域。
            value: bool 或常见字符串（true/false/开/关）。

        Returns:
            bool 目标状态。

        Raises:
            ActionFailedError: 传入值不可识别。

        示例:
            adapter.fill(content, "开")

        排查点:
            - 传入值为非布尔语义
            - 开关被禁用无法点击
        """
        target = self._normalize_bool(value)
        current = self.get(content)
        if current != target:
            # 只有当状态不一致时才切换，避免重复触发事件。
            self._switch_root(content).click()
        self._report_step("form.switch.fill", {"target": target, "before": current})
        return target

    def get(self, content: Locator) -> Any:
        """
        获取当前开关状态。

        Args:
            content: 字段内容区域。

        Returns:
            bool 状态。

        Raises:
            无显式异常。

        示例:
            adapter.get(content) -> True

        排查点:
            - aria-checked 未同步到 DOM
        """
        root = self._switch_root(content)
        if root.locator("[aria-checked='true']").count() > 0:
            return True
        if root.locator(".is-checked, .ant-switch-checked").count() > 0:
            return True
        return False

    def clear(self, content: Locator) -> None:
        """
        清空开关（关闭）。

        Args:
            content: 字段内容区域。

        Returns:
            None。

        Raises:
            无显式异常。

        示例:
            adapter.clear(content)

        排查点:
            - 组件没有可关闭状态或被禁用
        """
        if self.get(content):
            # clear 定义为关闭开关，符合布尔语义。
            self._switch_root(content).click()
            self._report_step("form.switch.clear", {"result": "off"})
        else:
            self._report_step("form.switch.clear", {"result": "noop"})

    def _switch_root(self, content: Locator) -> Locator:
        return content.locator(".el-switch, .ant-switch, [role='switch']").first

    def _normalize_bool(self, value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        text = str(value).strip().lower()
        truthy = {"true", "1", "yes", "y", "on", "开", "开启"}
        falsy = {"false", "0", "no", "n", "off", "关", "关闭"}
        if text in truthy:
            return True
        if text in falsy:
            return False
        raise ActionFailedError(
            "无法识别开关值",
            code="SWITCH_VALUE_INVALID",
            context={"value": value},
            url=self.waiter.page.url,
        )


class NumberInputAdapter(BaseControlAdapter):
    """
    数字输入控件适配器（InputNumber/Step）。

    适配 DOM:
        - Element UI/Plus: .el-input-number
        - Ant Design: .ant-input-number
        - 原生: input[type=number]

    典型场景:
        - 直接输入数字或步进输入
        - 读取数字值并转换为 int/float

    常见失败原因与排查:
        - 数字格式被控件拦截（检查输入顺序/是否需要 Enter）
        - 控件禁止空值导致 clear 不生效
        - 值为非数字字符串导致解析失败
    """

    control_type = ControlType.NUMBER_INPUT

    def detect(self, content: Locator) -> bool:
        """
        判断是否为数字输入控件。

        Args:
            content: 字段内容区域。

        Returns:
            True/False。

        Raises:
            无显式异常。

        示例:
            if adapter.detect(content):
                ...

        排查点:
            - 组件未渲染导致检测失败
        """
        return (
            content.locator(".el-input-number, .ant-input-number").count() > 0
            or content.locator("input[type='number']").count() > 0
        )

    def fill(self, content: Locator, value: Any) -> Any:
        """
        填充数字输入框。

        Args:
            content: 字段内容区域。
            value: int/float/数字字符串。

        Returns:
            实际填充值（int/float 或空字符串）。

        Raises:
            ActionFailedError: 输入值非数字。

        示例:
            adapter.fill(content, 12.5)

        排查点:
            - 控件不允许空值
            - 输入后格式化导致值被截断
        """
        parsed = self._parse_number(value)
        input_field = self._input_field(content)
        input_field.click()
        input_field.press("Control+A")
        input_field.press("Backspace")
        # 使用 type 逐字输入，避免组件格式化拦截导致 value 丢失。
        input_field.type(str(parsed))
        input_field.press("Enter")
        self._report_step("form.number.fill", {"value": parsed})
        return parsed

    def get(self, content: Locator) -> Any:
        """
        获取数字输入值。

        Args:
            content: 字段内容区域。

        Returns:
            int/float 或字符串。

        Raises:
            无显式异常。

        示例:
            adapter.get(content) -> 10

        排查点:
            - 输入框展示格式与实际值不一致
        """
        input_field = self._input_field(content)
        raw = input_field.input_value().strip()
        if raw == "":
            return ""
        try:
            number = float(raw)
        except ValueError:
            return raw
        if number.is_integer():
            return int(number)
        return number

    def clear(self, content: Locator) -> None:
        """
        清空数字输入框。

        Args:
            content: 字段内容区域。

        Returns:
            None。

        Raises:
            无显式异常。

        示例:
            adapter.clear(content)

        排查点:
            - 控件不允许空值导致回退为 0
        """
        input_field = self._input_field(content)
        input_field.click()
        input_field.press("Control+A")
        input_field.press("Backspace")
        if input_field.input_value().strip():
            # 部分数字控件不允许空值，回退为 0。
            input_field.type("0")
        self._report_step("form.number.clear", {"result": input_field.input_value()})

    def _input_field(self, content: Locator) -> Locator:
        field = content.locator(
            ".el-input-number input, .ant-input-number input, input[type='number']"
        )
        if field.count() == 0:
            raise ActionFailedError(
                "未找到数字输入框",
                code="NUMBER_INPUT_NOT_FOUND",
                context={"control_type": self.control_type.value},
                url=content.page.url,
            )
        return field.first

    def _parse_number(self, value: Any) -> Any:
        if isinstance(value, (int, float)):
            return value
        text = str(value).strip()
        if text == "":
            return ""
        try:
            return int(text)
        except ValueError:
            pass
        try:
            return float(text)
        except ValueError as exc:
            raise ActionFailedError(
                "数字输入不支持非数字字符串",
                code="NUMBER_INPUT_INVALID",
                context={"value": value},
                url=self.waiter.page.url,
            ) from exc


class UploadAdapter(BaseControlAdapter):
    """
    上传控件适配器（Upload）。

    适配 DOM:
        - Element UI/Plus: .el-upload + input[type=file]
        - Ant Design: .ant-upload + input[type=file]
        - 原生: input[type=file]

    典型场景:
        - 单文件/多文件上传
        - 读取上传列表

    常见失败原因与排查:
        - input[type=file] 被隐藏且未被定位到
        - 上传后异步未完成导致列表为空
        - 删除按钮未渲染或被权限隐藏
    """

    control_type = ControlType.UPLOAD

    def detect(self, content: Locator) -> bool:
        """
        判断是否为上传控件。

        Args:
            content: 字段内容区域。

        Returns:
            True/False。

        Raises:
            无显式异常。

        示例:
            if adapter.detect(content):
                ...

        排查点:
            - input[type=file] 被隐藏或未渲染
        """
        return (
            content.locator("input[type='file']").count() > 0
            or content.locator(".el-upload, .ant-upload").count() > 0
        )

    def fill(self, content: Locator, value: Any) -> Any:
        """
        上传文件（支持多文件）。

        Args:
            content: 字段内容区域。
            value: 文件路径或路径列表。

        Returns:
            文件路径列表。

        Raises:
            ActionFailedError: 未找到上传输入框。

        示例:
            adapter.fill(content, "/tmp/demo.png")

        排查点:
            - 上传后异步未完成，列表未刷新
            - 文件路径不存在导致浏览器拒绝上传
        """
        files = self._normalize_files(value)
        file_input = self._file_input(content)
        file_input.set_input_files(files)
        # 上传通常伴随异步加载或进度提示，优先等待 loading 消失。
        self.waiter.loading_gone(timeout_ms=30000)
        self._report_step("form.upload.fill", {"files": files})
        return files

    def get(self, content: Locator) -> Any:
        """
        获取已上传文件名列表。

        Args:
            content: 字段内容区域。

        Returns:
            文件名列表。

        Raises:
            无显式异常。

        示例:
            adapter.get(content) -> ["demo.png"]

        排查点:
            - 上传列表 DOM 结构被自定义
        """
        names: List[str] = []
        name_locators = content.locator(
            ".el-upload-list__item-name, .ant-upload-list-item-name, .el-upload-list__item"
        )
        for idx in range(name_locators.count()):
            text = (name_locators.nth(idx).text_content() or "").strip()
            if text:
                names.append(text)
        return names

    def clear(self, content: Locator) -> None:
        """
        清空上传列表。

        Args:
            content: 字段内容区域。

        Returns:
            None。

        Raises:
            ActionFailedError: 未找到删除按钮。

        示例:
            adapter.clear(content)

        排查点:
            - 删除按钮被隐藏或权限控制
        """
        remove_buttons = content.locator(self.probe.upload_remove_selector())
        if remove_buttons.count() == 0:
            error = ActionFailedError(
                "未找到上传删除按钮",
                code="UPLOAD_REMOVE_NOT_FOUND",
                context={
                    "control_type": self.control_type.value,
                    "selector": self.probe.upload_remove_selector(),
                    "troubleshoot": "检查是否存在上传列表或删除按钮被权限隐藏",
                },
                url=content.page.url,
            )
            if self.report:
                self.report.add_error(error)
            raise error
        for idx in range(remove_buttons.count()):
            remove_buttons.nth(idx).click()
        self._report_step("form.upload.clear", {"result": "clicked", "count": remove_buttons.count()})
        self.waiter.loading_gone(timeout_ms=30000)
        self._report_step("form.upload.clear", {"result": "cleared"})

    def _file_input(self, content: Locator) -> Locator:
        file_input = content.locator("input[type='file']")
        if file_input.count() == 0:
            file_input = content.locator(".el-upload input[type='file'], .ant-upload input[type='file']")
        if file_input.count() == 0:
            raise ActionFailedError(
                "未找到文件上传输入框",
                code="UPLOAD_INPUT_NOT_FOUND",
                context={"control_type": self.control_type.value},
                url=content.page.url,
            )
        return file_input.first

    def _normalize_files(self, value: Any) -> List[str]:
        if isinstance(value, (list, tuple, set)):
            return [str(item) for item in value]
        return [str(value)]


class TreeSelectAdapter(BaseControlAdapter):
    """
    树选择控件适配器（TreeSelect/Cascader-like）。

    适配 DOM:
        - Element UI/Plus: .el-tree-select + .el-tree
        - Ant Design: .ant-select-tree / .ant-tree
        - 其他: 下拉面板内包含树节点

    典型场景:
        - 通过路径选择树节点（如 A/B/C）
        - 读取当前选中节点文本

    常见失败原因与排查:
        - 面板未展开导致节点无法定位
        - 远程树未加载完成
        - 路径节点不存在或名称不一致
    """

    control_type = ControlType.TREE_SELECT

    def detect(self, content: Locator) -> bool:
        """
        判断是否为树选择控件。

        Args:
            content: 字段内容区域。

        Returns:
            True/False。

        Raises:
            无显式异常。

        示例:
            if adapter.detect(content):
                ...

        排查点:
            - 组件未渲染导致检测失败
        """
        return (
            content.locator(".el-tree-select, .el-tree").count() > 0
            or content.locator(".ant-select-tree, .ant-tree").count() > 0
        )

    def fill(self, content: Locator, value: Any) -> Any:
        """
        通过路径或节点文本选择树节点。

        Args:
            content: 字段内容区域。
            value: 节点文本或路径（例如 A/B/C）。

        Returns:
            实际选择的文本。

        Raises:
            ActionFailedError: 节点不存在。

        示例:
            adapter.fill(content, "区域/华东/上海")

        排查点:
            - 面板未展开导致节点不可见
            - 搜索未命中导致节点不可见
        """
        current_value = self._normalize_text(self.get(content))
        if self._should_auto_first(value):
            trigger = content.locator(".el-tree-select, .el-select, .ant-select").first
            trigger.click()
            panel = self._latest_visible_panel(
                content.page,
                self.probe.tree_dropdown_selector(),
                panel_type="tree_select",
            )
            node = self._first_tree_node(panel)
            if node is None:
                error = ActionFailedError(
                    "未找到可用树节点",
                    code="TREE_NODE_NOT_FOUND",
                    context={"value": value},
                    url=content.page.url,
                )
                if self.report:
                    self.report.add_error(error)
                raise error
            node.click()
            selected = (node.text_content() or "").strip()
            self._report_step("form.tree_select.auto_first", {"value": selected})
            return selected

        if self._should_auto_next(value):
            trigger = content.locator(".el-tree-select, .el-select, .ant-select").first
            trigger.click()
            panel = self._latest_visible_panel(
                content.page,
                self.probe.tree_dropdown_selector(),
                panel_type="tree_select",
            )
            node = self._next_tree_node(panel, current_value)
            node.click()
            selected = (node.text_content() or "").strip()
            self._report_step("form.tree_select.auto_next", {"current": current_value, "selected": selected})
            return selected

        value_text = str(value).strip()
        trigger = content.locator(".el-tree-select, .el-select, .ant-select").first
        trigger.click()
        panel = self._latest_visible_panel(
            content.page,
            self.probe.tree_dropdown_selector(),
            panel_type="tree_select",
        )
        segments = [seg for seg in value_text.split("/") if seg]
        search_input = panel.locator(self.probe.select_search_input_selector())
        if search_input.count() == 0:
            # 搜索框可能位于触发区域而非面板内，需回退到 content。
            search_input = content.locator(self.probe.select_search_input_selector())
        for idx, segment in enumerate(segments):
            if search_input.count() > 0:
                # 只有当控件支持搜索时才输入关键词，避免干扰树结构的层级展示。
                search_input.first.fill(segment)
            node = self._find_tree_node(panel, segment)
            if node is None:
                error = ActionFailedError(
                    "未找到树节点",
                    code="TREE_NODE_NOT_FOUND",
                    context={"segment": segment, "value": value_text},
                    url=content.page.url,
                )
                if self.report:
                    self.report.add_error(error)
                raise error
            if idx < len(segments) - 1:
                self._expand_node_if_needed(node)
            else:
                node.click()
        self._report_step("form.tree_select.fill", {"value": value_text})
        return value_text

    def get(self, content: Locator) -> Any:
        """
        获取已选树节点文本。

        Args:
            content: 字段内容区域。

        Returns:
            文本或文本列表。

        Raises:
            无显式异常。

        示例:
            adapter.get(content) -> "上海"

        排查点:
            - 多选场景下返回列表
        """
        selected_tags = content.locator(
            ".el-select__selected-item, .el-tag__content, .ant-select-selection-item, "
            ".ant-select-selection-overflow-item"
        )
        values = []
        for idx in range(selected_tags.count()):
            text = (selected_tags.nth(idx).text_content() or "").strip()
            if text:
                values.append(text)
        if len(values) <= 1:
            return values[0] if values else ""
        return values

    def clear(self, content: Locator) -> None:
        """
        清空树选择。

        Args:
            content: 字段内容区域。

        Returns:
            None。

        Raises:
            无显式异常。

        示例:
            adapter.clear(content)

        排查点:
            - clear 图标不存在需改用 Backspace
        """
        clear_btn = content.locator(self.probe.select_clear_selector())
        if clear_btn.count() > 0:
            clear_btn.first.click()
            self._report_step("form.tree_select.clear", {"result": "clicked"})
            return
        # 仅在没有 clear 图标时使用 Backspace，避免误清空其他字段。
        input_box = content.locator(self.probe.select_search_input_selector())
        if input_box.count() > 0:
            input_box.first.click()
            input_box.first.press("Backspace")
            self._report_step("form.tree_select.clear", {"result": "backspace"})
        else:
            self._report_step("form.tree_select.clear", {"result": "noop"})

    def _find_tree_node(self, panel: Locator, text: str) -> Optional[Locator]:
        nodes = panel.locator(
            "xpath=.//*[contains(@class,'el-tree-node__label') or contains(@class,'ant-tree-title')]"
        )
        for idx in range(nodes.count()):
            node = nodes.nth(idx)
            if (node.text_content() or "").strip() == text:
                return node
        return None

    def _first_tree_node(self, panel: Locator) -> Optional[Locator]:
        self.waiter.until(
            lambda: panel.locator(".el-tree-node__label, .ant-tree-title").count() > 0,
            timeout_ms=8000,
            reason="等待树节点加载",
        )
        nodes = panel.locator(".el-tree-node__label, .ant-tree-title")
        for idx in range(nodes.count()):
            node = nodes.nth(idx)
            text = (node.text_content() or "").strip()
            if text:
                return node
        return None

    def _next_tree_node(self, panel: Locator, current_value: str) -> Locator:
        self.waiter.until(
            lambda: panel.locator(".el-tree-node__label, .ant-tree-title").count() > 0,
            timeout_ms=8000,
            reason="等待树节点加载",
        )
        current_norm = self._normalize_text(current_value)
        fallback = self._first_tree_node(panel)
        nodes = panel.locator(".el-tree-node__label, .ant-tree-title")
        for idx in range(nodes.count()):
            node = nodes.nth(idx)
            text = self._normalize_text(node.text_content())
            if text and text != current_norm:
                return node
        if fallback is not None:
            return fallback
        error = ActionFailedError(
            "未找到可用树节点",
            code="TREE_NODE_NOT_FOUND",
            context={"current": current_value, "mode": "auto_next"},
            url=panel.page.url,
        )
        if self.report:
            self.report.add_error(error)
        raise error

    def _expand_node_if_needed(self, node: Locator) -> None:
        expand_icon = node.locator(
            "xpath=ancestor::*[contains(@class,'el-tree-node') or contains(@class,'ant-tree-node')][1]"
            "//span[contains(@class,'el-tree-node__expand-icon') or contains(@class,'ant-tree-switcher')]"
        )
        if expand_icon.count() > 0:
            class_name = expand_icon.first.get_attribute("class") or ""
            is_expanded = "is-expanded" in class_name or "ant-tree-switcher_open" in class_name
            # 仅在未展开时点击展开，避免重复点击导致折叠。
            if not is_expanded:
                expand_icon.first.click()


class RemoteSelectAdapter(BaseControlAdapter):
    """
    远程/搜索/虚拟滚动 Select 适配器。

    适配 DOM:
        - Element UI/Plus: 可搜索 el-select + .el-select-dropdown__wrap
        - Ant Design: 可搜索 ant-select + .rc-virtual-list
        - 其他: 输入框具备 aria-autocomplete 且面板为虚拟列表

    典型场景:
        - 输入关键字后加载选项
        - 虚拟滚动列表中选择选项

    常见失败原因与排查:
        - 面板未打开或选项加载超时
        - 目标项不在当前可见窗口，需要滚动
        - 远程搜索接口未返回匹配项
    """

    control_type = ControlType.REMOTE_SELECT

    def detect(self, content: Locator) -> bool:
        """
        判断是否为远程/搜索/虚拟滚动 Select。

        Args:
            content: 字段内容区域。

        Returns:
            True/False。

        Raises:
            无显式异常。

        示例:
            if adapter.detect(content):
                ...

        排查点:
            - 面板未渲染导致虚拟列表检测失败
        """
        has_select = content.locator(".el-select, .ant-select").count() > 0
        has_search = content.locator(self.probe.select_search_input_selector()).count() > 0
        has_search_class = content.locator(
            ".el-select--filterable, .el-select.is-filterable, "
            ".ant-select-show-search, .ant-select-auto-complete, .ant-select-search"
        ).count() > 0
        return has_select and (has_search or has_search_class)

    def fill(self, content: Locator, value: Any) -> Any:
        """
        搜索并选择远程选项。

        Args:
            content: 字段内容区域。
            value: 目标选项文本。

        Returns:
            实际选择文本。

        Raises:
            ActionFailedError: 选项未找到或加载超时。

        示例:
            adapter.fill(content, "华东区域")

        排查点:
            - 远程接口未返回数据
            - 目标项不在当前视口需滚动
        """
        current_value = self._normalize_text(self.get(content))
        trigger = content.locator(".el-select, .ant-select").first
        trigger.click()
        panel = self._latest_visible_panel(
            content.page,
            self.probe.select_dropdown_selector(),
            panel_type="remote_select",
        )
        if self._should_auto_next(value):
            self.waiter.until(
                lambda: panel.locator(self.probe.select_option_selector()).count() > 0,
                timeout_ms=8000,
                reason="等待远程选项加载",
            )
            option = self._next_remote_option(panel, current_value)
            option.click()
            selected = (option.text_content() or "").strip()
            self._report_step("form.remote_select.auto_next", {"current": current_value, "selected": selected})
            return selected
        if self._should_auto_first(value):
            self.waiter.until(
                lambda: panel.locator(self.probe.select_option_selector()).count() > 0,
                timeout_ms=8000,
                reason="等待远程选项加载",
            )
            option = self._first_remote_option(panel)
            if option is None:
                error = ActionFailedError(
                    "远程选项未找到",
                    code="REMOTE_SELECT_OPTION_NOT_FOUND",
                    context={"value": value},
                    url=panel.page.url,
                )
                if self.report:
                    self.report.add_error(error)
                raise error
            option.click()
            selected = (option.text_content() or "").strip()
            self._report_step("form.remote_select.auto_first", {"value": selected})
            return selected

        value_text = str(value).strip()
        search_input = content.locator(self.probe.select_search_input_selector())
        if search_input.count() > 0:
            search_input.first.fill(value_text)
            self._wait_remote_api_response(content.page, value_text)
        self.waiter.until(
            lambda: panel.locator(self.probe.select_option_selector()).count() > 0,
            timeout_ms=8000,
            reason="等待远程选项加载",
        )
        self._select_option_with_scroll(panel, value_text)
        self._report_step("form.remote_select.fill", {"value": value_text})
        return value_text

    def get(self, content: Locator) -> Any:
        """
        获取当前选择的文本。

        Args:
            content: 字段内容区域。

        Returns:
            选中文本。

        Raises:
            无显式异常。

        示例:
            adapter.get(content) -> "华东区域"

        排查点:
            - 选中项使用标签模式需另行读取
        """
        text = content.locator(
            ".el-select__selected-item, .ant-select-selection-item"
        ).first.text_content()
        return (text or "").strip()

    def clear(self, content: Locator) -> None:
        """
        清空远程选择值。

        Args:
            content: 字段内容区域。

        Returns:
            None。

        Raises:
            无显式异常。

        示例:
            adapter.clear(content)

        排查点:
            - clear 图标不可用需使用 Backspace
        """
        clear_btn = content.locator(self.probe.select_clear_selector())
        if clear_btn.count() > 0:
            clear_btn.first.click()
            self._report_step("form.remote_select.clear", {"result": "clicked"})
            return
        input_box = content.locator(self.probe.select_search_input_selector())
        if input_box.count() > 0:
            input_box.first.click()
            input_box.first.press("Backspace")
            self._report_step("form.remote_select.clear", {"result": "backspace"})
        else:
            self._report_step("form.remote_select.clear", {"result": "noop"})

    def _select_option_with_scroll(self, panel: Locator, value_text: str) -> None:
        start = time.time()
        seen: List[str] = []
        scroll_box = panel.locator(self.probe.select_scroll_container_selector())
        while (time.time() - start) * 1000 < 10000:
            options = panel.locator(self.probe.select_option_selector())
            current = self._option_texts(options)
            seen = list(dict.fromkeys(seen + current))[:20]
            for idx in range(options.count()):
                option = options.nth(idx)
                text = (option.text_content() or "").strip()
                if text == value_text:
                    option.click()
                    return
            if scroll_box.count() == 0:
                # 无滚动容器时只能基于当前可见选项判断，避免死循环。
                break
            prev_snapshot = current
            scroll_box.first.evaluate("el => el.scrollBy(0, el.clientHeight)")
            self._report_step(
                "form.remote_select.scroll",
                {"seen": seen, "reason": "option_not_in_view"},
            )
            # 等待列表更新，避免滚动过快导致选项未刷新。
            self.waiter.until(
                lambda: self._option_texts(panel.locator(self.probe.select_option_selector()))
                != prev_snapshot,
                timeout_ms=800,
                interval_ms=100,
                reason="等待虚拟列表刷新",
            )
        error = ActionFailedError(
            "远程选项未找到",
            code="REMOTE_SELECT_OPTION_NOT_FOUND",
            context={"value": value_text, "seen": seen},
            url=panel.page.url,
        )
        if self.report:
            self.report.add_error(error)
        raise error

    def _wait_remote_api_response(self, page: Page, keyword: str) -> None:
        try:
            page.wait_for_response(
                lambda resp: resp.ok
                and resp.request.method in {"GET", "POST"}
                and keyword in resp.url,
                timeout=5000,
            )
            self._report_step("form.remote_select.api_wait", {"keyword": keyword, "result": "ok"})
        except Exception:
            self._report_step("form.remote_select.api_wait", {"keyword": keyword, "result": "timeout"})

    def _option_texts(self, options: Locator) -> List[str]:
        texts = []
        for idx in range(options.count()):
            text = (options.nth(idx).text_content() or "").strip()
            if text:
                texts.append(text)
        return texts

    def _first_remote_option(self, panel: Locator) -> Optional[Locator]:
        options = panel.locator(".el-select-dropdown__item:not(.is-disabled)")
        for idx in range(options.count()):
            option = options.nth(idx)
            if (option.text_content() or "").strip():
                return option
        options = panel.locator(".ant-select-item-option:not(.ant-select-item-option-disabled)")
        for idx in range(options.count()):
            option = options.nth(idx)
            if (option.text_content() or "").strip():
                return option
        return None

    def _next_remote_option(self, panel: Locator, current_value: str) -> Locator:
        current_norm = self._normalize_text(current_value)
        fallback = self._first_remote_option(panel)
        options = panel.locator(".el-select-dropdown__item:not(.is-disabled)")
        for idx in range(options.count()):
            option = options.nth(idx)
            text = self._normalize_text(option.text_content())
            if text and text != current_norm:
                return option
        options = panel.locator(".ant-select-item-option:not(.ant-select-item-option-disabled)")
        for idx in range(options.count()):
            option = options.nth(idx)
            text = self._normalize_text(option.text_content())
            if text and text != current_norm:
                return option
        if fallback is not None:
            return fallback
        error = ActionFailedError(
            "远程选项未找到",
            code="REMOTE_SELECT_OPTION_NOT_FOUND",
            context={"current": current_value, "mode": "auto_next"},
            url=panel.page.url,
        )
        if self.report:
            self.report.add_error(error)
        raise error


class TableSelectAdapter(BaseControlAdapter):
    """
    弹窗表格选择器适配器（TableSelect）。

    适配场景:
        - 点击按钮/输入框后弹出选择弹窗
        - 弹窗内有表格，选择行后点击确定
    """

    control_type = ControlType.TABLE_SELECT

    def detect(self, content: Locator) -> bool:
        trigger = content.locator(
            "button:visible, .el-button:visible, .ant-btn:visible, "
            ".el-input-group__append button, .ant-input-group-addon button"
        )
        placeholder = content.locator("input[readonly], input[aria-readonly='true']").count() > 0
        return trigger.count() > 0 and placeholder

    def fill(self, content: Locator, value: Any) -> Any:
        trigger = content.locator(
            "button:visible, .el-button:visible, .ant-btn:visible, "
            ".el-input-group__append button, .ant-input-group-addon button"
        ).first
        trigger.click()
        dialog = self._wait_dialog_open(content.page)
        selected = self._select_in_dialog(dialog, value)
        self._confirm_dialog(dialog)
        self._wait_dialog_close(content.page)
        return selected

    def get(self, content: Locator) -> Any:
        target = content.locator("input, textarea").first
        try:
            return target.input_value()
        except Exception:
            return (target.text_content() or "").strip()

    def _wait_dialog_open(self, page: Page) -> Locator:
        selector = (
            ".el-dialog:visible, .el-overlay-dialog:visible, .el-message-box:visible, "
            ".ant-modal:visible, [role='dialog']:visible"
        )
        self.waiter.until(
            lambda: page.locator(selector).count() > 0,
            timeout_ms=10000,
            reason="等待表格选择弹窗打开",
            name="wait.table_select.dialog_open",
        )
        return page.locator(selector).last

    def _wait_dialog_close(self, page: Page) -> None:
        selector = (
            ".el-dialog:visible, .el-overlay-dialog:visible, .el-message-box:visible, "
            ".ant-modal:visible, [role='dialog']:visible"
        )
        self.waiter.until(
            lambda: page.locator(selector).count() == 0,
            timeout_ms=10000,
            reason="等待表格选择弹窗关闭",
            name="wait.table_select.dialog_close",
        )

    def _select_in_dialog(self, dialog: Locator, value: Any) -> Any:
        if isinstance(value, dict) and value:
            for row_idx in range(dialog.locator("tbody tr").count()):
                row = dialog.locator("tbody tr").nth(row_idx)
                text = (row.text_content() or "").strip()
                if all(str(v) in text for v in value.values()):
                    row.click()
                    return value
        rows = dialog.locator("tbody tr")
        if rows.count() > 0:
            rows.first.click()
            return value
        raise ElementNotFoundError(
            "未找到表格选择项",
            code="TABLE_SELECT_OPTION_NOT_FOUND",
            context={"value": value},
            url=dialog.page.url,
        )

    def _confirm_dialog(self, dialog: Locator) -> None:
        btn = dialog.locator(
            "xpath=.//button[.//span[normalize-space()='确定'] or normalize-space()='确定' "
            "or .//span[normalize-space()='确认'] or normalize-space()='确认' "
            "or .//span[normalize-space()='选择'] or normalize-space()='选择']"
        )
        if btn.count() > 0:
            btn.first.click()
            return
        footer = dialog.locator(".el-dialog__footer, .el-message-box__btns, .ant-modal-footer")
        if footer.count() > 0:
            footer.locator("button").first.click()
            return
        raise ElementNotFoundError(
            "未找到表格选择确认按钮",
            code="TABLE_SELECT_CONFIRM_NOT_FOUND",
            context={},
            url=dialog.page.url,
        )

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
            adapter(
                waiter=self.waiter,
                probe=self.probe,
                report=self.report,
            )
            for adapter in self.ADAPTERS
        ]

    ADAPTERS = [
        RadioAdapter,
        CheckboxAdapter,
        SwitchAdapter,
        NumberInputAdapter,
        UploadAdapter,
        TableSelectAdapter,
        TreeSelectAdapter,
        RemoteSelectAdapter,
        SelectAdapter,
        DatePickerAdapter,
        DictSelectAdapter,
        JsonInputAdapter,
        InputAdapter,
    ]

    def extract_fields(self, root: Locator) -> List[FieldMeta]:
        """
        抽取表单字段元信息（查询区/弹窗通用）。
        关键：对 label 读取必须“非阻塞”，避免某个 form-item 缺 label 导致 30s 卡死。
        """
        fields: List[FieldMeta] = []

        items = root.locator(".el-form-item:visible, .ant-form-item:visible, .form-item:visible")
        for i in range(items.count()):
            item = items.nth(i)

            # 1) label：必须先判断存在；读取用短超时；失败直接跳过该项
            label_loc = item.locator(
                ".el-form-item__label, .ant-form-item-label, .form-item__label, label"
            )
            if label_loc.count() == 0:
                continue
            try:
                label_raw = (label_loc.first.text_content(timeout=600) or "").strip()
            except Exception:
                continue

            label = self._normalize_label(label_raw)
            if not label:
                continue

            # 2) content：允许不存在（某些布局特殊），后续 detect_control 会兜底
            content = item.locator(
                ".el-form-item__content, .ant-form-item-control, .form-item__content"
            )
            required = item.locator(".is-required, .ant-form-item-required").count() > 0

            control_type = self.detect_control(content)

            placeholder = ""
            try:
                placeholder = content.locator("input, textarea").first.get_attribute("placeholder") or ""
            except Exception:
                placeholder = ""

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

        # if self.report:
        #     labels = [f.label for f in fields]
        #     self.report.add_step("form.extract_fields", {"labels": labels, "count": len(labels)})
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
        try:
            actual = self.fill_content(content, value, control_type=control_type)
        except Exception as exc:
            if self.report:
                self.report.add_field_action("fill", label, value, control_type.value, "fail")
                self.report.add_error(exc)
            raise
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
        try:
            value = self._adapter(control_type).get(content)
        except Exception as exc:
            if self.report:
                self.report.add_field_action("get", label, "", control_type.value, "fail")
                self.report.add_error(exc)
            raise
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
        try:
            self._adapter(control_type).clear(content)
        except Exception as exc:
            if self.report:
                self.report.add_field_action("clear", label, "", control_type.value, "fail")
                self.report.add_error(exc)
            raise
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
