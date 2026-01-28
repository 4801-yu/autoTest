from __future__ import annotations

from typing import Any, Dict, List, Tuple, Optional

from config.test_config import test_config
from utils.helpers import ActionFailedError, AssertionFailedError
from utils.ui.asserts.table_asserts import normalize_table_value

from .base_stage import BaseStage

_KEY_PATTERNS = ["编码", "名称", "单号", "编号", "code", "name", "id"]


def _normalize_criteria(criteria: Dict[str, Any]) -> Dict[str, str]:
    return {k: str(v) for k, v in (criteria or {}).items() if v not in (None, "")}


def _matches_pattern(label: str) -> bool:
    lower = (label or "").lower()
    return any(token.lower() in lower for token in _KEY_PATTERNS)


def _is_non_empty_row(row: Dict[str, Any]) -> bool:
    return any(normalize_table_value(v) for v in (row or {}).values())


class DeleteStage(BaseStage):
    """
    删除逻辑（按你的最新要求）：
      1) 表格有数据：勾选第一行 -> 点击“批量删除”
      2) 表格无数据：先新增一条 -> 再执行删除
    """

    def __init__(self) -> None:
        super().__init__(name="delete", description="Delete a record")

    def _execute_impl(self) -> Dict[str, Any]:
        if not self._has_delete_capability():
            raise ActionFailedError(
                "页面不支持删除/批量删除",
                code="CAPABILITY_MISSING",
                context={"action": "DELETE"},
                url=self.context.base_test.page.url,
            )

        # 选目标行：按需求固定第一行；无数据则先新增再取第一行
        row_index, target_row, criteria, created = self._select_first_row_or_create()

        self._emit_action_executing(
            "DELETE",
            summary="Execute delete (batch by first row)",
            criteria=criteria,
            row_index=row_index,
            created_for_delete=created,
        )

        # 执行：勾选第一行 -> 批量删除 -> 确认 -> 等待 -> 验证
        table = self.context.base_test.table_utils
        before_count = table.row_count()

        self._check_first_row(row_index)
        self._click_batch_delete()
        self._confirm_delete()
        self.context.base_test.record_unique_hint("|".join([f"{k}={v}" for k, v in criteria.items()]))
        wait_info = self.context.base_test.after_mutation(
            "delete",
            timeout_ms=test_config.WAIT.get("delete_budget_ms", 15000),
        )
        self._verify_deleted(criteria, before_count=before_count)

        self.context.verification_data.update({"criteria": criteria})

        result = {
            "summary": "Delete succeeded",
            "criteria": criteria,
            "mode": "batch_first_row",
            "deleted": True,
            "target_row": target_row,
            "created_for_delete": created,
            "after_mutation": wait_info,
        }
        self._emit_action_completed("DELETE", result, status="PASSED")
        return result

    # ---------------- capability & selection ----------------

    def _has_delete_capability(self) -> bool:
        """
        本 stage 按需求必须走“批量删除”路径：
        - 优先使用 capabilities['batch_delete'] / capabilities['delete']
        - 否则退化到页面可见按钮文本判定“批量删除/删除”
        """
        capabilities = self.context.capabilities or {}
        if capabilities.get("batch_delete") or capabilities.get("delete"):
            return True

        page = self.context.base_test.page
        locator = page.locator(
            "button:visible, .el-button:visible, .ant-btn:visible, a:visible, [role='button']:visible"
        )
        texts = locator.all_text_contents() if locator.count() > 0 else []
        normalized = ["".join((t or "").split()) for t in texts]
        if any("批量删除" in t for t in normalized):
            return True
        if any(t == "删除" or "删除" in t for t in normalized):
            return True
        return page.locator("[aria-label*='删除']:visible, [title*='删除']:visible").count() > 0

    def _create_criteria(self) -> Dict[str, str]:
        """
        如果上游 create stage 已执行，优先用其 criteria 做定位验证。
        """
        create_result = self.context.stage_results.get("create", {}).get("result", {})
        criteria = create_result.get("criteria") if isinstance(create_result, dict) else None
        return _normalize_criteria(criteria or {})

    def _select_first_row_or_create(self) -> Tuple[int, Dict[str, Any], Dict[str, str], bool]:
        """
        按需求固定取第一行；若无数据则新增一条再取第一行。
        返回: (row_index, row_dict, criteria, created_for_delete)
        """
        table = self.context.base_test.table_utils

        # 先尝试：如果 create stage 有 criteria，优先用它定位（更稳定）
        create_criteria = self._create_criteria()
        if create_criteria:
            row_match = table.find_row(
                create_criteria,
                contains=True,
                limit=test_config.WAIT.get("find_row_limit", 20),
                timeout_ms=test_config.WAIT.get("find_row_timeout_ms", 8000),
            )
            if row_match is not None:
                row_index, row_dict = row_match
                return row_index, row_dict, create_criteria, False  # 已存在，无需本 stage 新增

        rows = table.get_rows(limit=1)
        if not rows:
            # 无数据：先新增一条
            self._ensure_row_exists_by_create()
            rows = table.get_rows(limit=1)

        if not rows:
            raise ActionFailedError(
                "新增后表格仍无数据，无法删除",
                code="TABLE_NO_DATA_FOR_DELETE_AFTER_CREATE",
                url=self.context.base_test.page.url,
            )

        row = rows[0]
        if not _is_non_empty_row(row):
            # 即使第一行是空行也不符合删除目标
            raise ActionFailedError(
                "第一行为空数据，无法删除",
                code="TABLE_FIRST_ROW_EMPTY",
                context={"row_preview": row},
                url=self.context.base_test.page.url,
            )

        criteria = self._build_criteria_from_row(row)
        return 0, row, criteria, True  # 这里标记 True：因为本 stage 会在无数据时主动新增

    # ---------------- create helper (when empty) ----------------

    def _ensure_row_exists_by_create(self) -> None:
        """
        当表格无数据时：点击“新增” -> 自动填写 -> 提交 -> 等待刷新。
        尽量复用 base_test 的 finder/form_utils/submit_dialog/waiter。
        """
        base = self.context.base_test
        page = base.page

        # 1) 点击“新增”
        try:
            base.finder.button("新增").click()
        except Exception as exc:  # noqa: BLE001
            raise ActionFailedError(
                "表格无数据且未找到“新增”按钮，无法自动补数据后再删除",
                code="CREATE_BUTTON_NOT_FOUND",
                context={"error": str(exc)},
                url=page.url,
            ) from exc

        # 2) 等弹窗
        try:
            base.waiter.dialog_ready(timeout_ms=10000)
        except Exception:
            pass

        dialog_root = base.dialog_utils.current_root()
        if dialog_root is None:
            raise ActionFailedError("未找到新增弹窗", code="DIALOG_NOT_FOUND", url=page.url)

        # 3) 自动填写（尽量填满可写字段；跳过 disabled/readonly/display_only/upload）
        fields = base.form_utils.extract_fields(dialog_root)

        fill_map: Dict[str, Any] = {}
        for field in fields:
            if getattr(field, "disabled", False):
                continue

            control_type = getattr(field, "control_type", "")
            label = getattr(field, "label", "") or ""
            if not label:
                continue

            # upload 等复杂控件跳过
            if "upload" in str(control_type).lower():
                continue

            # 尽量用新增的造数风格：auto_ 前缀，便于识别
            desired = self._next_create_value(field)
            fill_map[label] = desired

        for label, desired in fill_map.items():
            try:
                base.form_utils.fill(dialog_root, label, desired, strict=False)
            except Exception as exc:  # noqa: BLE001
                raise ActionFailedError(
                    "新增字段填充失败",
                    code="CREATE_FILL_FAILED",
                    context={"label": label, "value": desired, "error": str(exc)},
                    url=page.url,
                ) from exc

        ok, msg = base.submit_dialog(wait_refresh=False)
        if not ok:
            raise AssertionError(f"新增提交失败: {msg}")

        # 4) CRUD 统一等待入口
        base.after_mutation("create", timeout_ms=test_config.WAIT.get("submit_budget_ms", 10000))

    def _next_create_value(self, field: Any) -> Any:
        """
        新增造值策略（与删除 stage 场景匹配：只需保证能创建成功）。
        """
        label = getattr(field, "label", "") or "field"
        control_type = str(getattr(field, "control_type", "")).lower()

        # 兼容常见类型关键词；不依赖具体枚举类型，避免 import 风险
        if any(k in control_type for k in ["input", "text", "textarea", "json"]):
            return f"auto_{label}_{self._ts()}"[:100]
        if any(k in control_type for k in ["select", "radio", "checkbox", "tree"]):
            return "__AUTO_NEXT__"
        if any(k in control_type for k in ["date", "time"]):
            return "__AUTO_TODAY__"
        if any(k in control_type for k in ["number", "digit"]):
            return 1
        if any(k in control_type for k in ["switch", "toggle"]):
            return True
        return f"auto_{label}_{self._ts()}"[:100]

    @staticmethod
    def _ts() -> str:
        # 仅用于生成短唯一后缀
        import time as _t

        return _t.strftime("%H%M%S", _t.localtime())

    def _wait_after_submit(self) -> None:
        base_test = self.context.base_test
        wait_cfg = test_config.WAIT
        ok = base_test.waiter.wait_with_budget(
            wait_cfg.get("submit_budget_ms", 10000),
            checks=[
                ("dialog_gone", base_test.waiter.try_dialog_gone, {"selector": "dialog"}),
                ("table_ready", base_test.waiter.try_table_ready, {"selector": "table_root"}),
                ("loading_gone", base_test.waiter.try_loading_gone, {"selector": "loading"}),
            ],
            fallback_checks=[
                ("network_idle", lambda: base_test.waiter.try_network_idle(300), {"state": "networkidle"}),
            ],
            poll_ms=200,
            fast_ms=wait_cfg.get("fast_timeout_ms", 1500),
            reason="新增后等待页面就绪",
            name="wait.delete.create_after_submit",
        )
        if not ok:
            raise ActionFailedError(
                "新增后页面未在预算内就绪",
                code="DELETE_CREATE_WAIT_TIMEOUT",
                context={"budget_ms": wait_cfg.get("submit_budget_ms", 10000)},
                url=base_test.page.url,
            )

    # ---------------- delete actions (batch-first-row) ----------------

    def _check_first_row(self, row_index: int) -> None:
        """
        按你的页面元素：VXE 行内 checkbox 在第一列:
          span.vxe-cell--checkbox （勾选后会带 is--checked，行也会有 row--checked）:contentReference[oaicite:2]{index=2}

        优先使用 table_utils.toggle_row_checkbox；若不可靠则用 DOM 兜底。
        """
        table = self.context.base_test.table_utils

        # 1) 优先走 table_utils（如果已有稳定实现）
        if hasattr(table, "toggle_row_checkbox"):
            try:
                table.toggle_row_checkbox(row_index, checked=True)
                return
            except Exception:
                # 降级到 DOM 方式
                pass

        row = self._row_locator(row_index)
        if row is None or row.count() == 0:
            raise ActionFailedError(
                "未找到目标行，无法勾选",
                code="TABLE_ROW_NOT_FOUND",
                context={"row_index": row_index},
                url=self.context.base_test.page.url,
            )

        # checkbox wrapper：span.vxe-cell--checkbox（勾选后含 is--checked）
        checkbox = row.locator("css=span.vxe-cell--checkbox")
        if checkbox.count() == 0:
            raise ActionFailedError(
                "未找到行内勾选框，无法批量删除",
                code="ROW_CHECKBOX_NOT_FOUND",
                context={"row_index": row_index},
                url=self.context.base_test.page.url,
            )

        # 已勾选则直接返回
        cls = checkbox.first.get_attribute("class") or ""
        if "is--checked" in cls or ("row--checked" in (row.get_attribute("class") or "")):
            return

        # 点击勾选框图标或 wrapper
        icon = checkbox.first.locator("css=.vxe-checkbox--icon")
        try:
            (icon.first if icon.count() > 0 else checkbox.first).click(timeout=3000)
        except Exception as exc:  # noqa: BLE001
            raise ActionFailedError(
                "勾选第一行失败",
                code="ROW_CHECKBOX_CLICK_FAILED",
                context={"row_index": row_index, "error": str(exc)},
                url=self.context.base_test.page.url,
            ) from exc

        # 再校验一次
        cls2 = checkbox.first.get_attribute("class") or ""
        if "is--checked" not in cls2 and ("row--checked" not in (row.get_attribute("class") or "")):
            raise ActionFailedError(
                "勾选后未呈现选中状态",
                code="ROW_CHECKBOX_NOT_CHECKED",
                context={"row_index": row_index, "checkbox_class": cls2},
                url=self.context.base_test.page.url,
            )

    def _click_batch_delete(self) -> None:
        """
        点击批量删除按钮（按需求只点“批量删除”）。
        """
        finder = getattr(self.context.base_test, "finder", None)

        # 优先 finder.button
        if finder is not None:
            try:
                finder.button("批量删除").click()
                return
            except Exception:
                pass

        page = self.context.base_test.page
        btn = page.locator(
            "button:has-text('批量删除'), .el-button:has-text('批量删除'), .ant-btn:has-text('批量删除'), a:has-text('批量删除')"
        )
        if btn.count() == 0:
            raise ActionFailedError(
                "未找到“批量删除”按钮",
                code="BATCH_DELETE_BUTTON_NOT_FOUND",
                url=page.url,
            )
        btn.first.click()

    # ---------------- post delete ----------------

    def _confirm_delete(self) -> None:
        dialog_utils = self.context.base_test.dialog_utils
        for text in ["确定", "确认", "是"]:
            try:
                dialog_utils.confirm(text=text)
                return
            except Exception:
                continue

    def _wait_post_delete(self) -> None:
        base_test = self.context.base_test
        wait_cfg = test_config.WAIT
        try:
            base_test.notification.wait_success(keyword="成功", timeout_ms=wait_cfg.get("notification_timeout_ms", 5000))
        except Exception as exc:  # noqa: BLE001
            self.context.add_warning("删除后未捕获成功提示", {"error": str(exc)})

        table = base_test.table_utils
        before_count = table.row_count()

        def _row_count_changed() -> bool:
            return table.row_count() != before_count

        ok = base_test.waiter.wait_with_budget(
            wait_cfg.get("delete_budget_ms", 15000),
            checks=[
                ("row_count_changed", _row_count_changed, {"before": before_count}),
                ("table_ready", base_test.waiter.try_table_ready, {"selector": "table_root"}),
                ("loading_gone", base_test.waiter.try_loading_gone, {"selector": "loading"}),
            ],
            fallback_checks=[
                ("network_idle", lambda: base_test.waiter.try_network_idle(300), {"state": "networkidle"}),
            ],
            poll_ms=200,
            fast_ms=wait_cfg.get("fast_timeout_ms", 1500),
            reason="删除后等待页面刷新",
            name="wait.delete.post_action",
            detail={"before_count": before_count},
        )
        if not ok:
            raise ActionFailedError(
                "删除后页面未在预算内刷新",
                code="DELETE_WAIT_TIMEOUT",
                context={"budget_ms": wait_cfg.get("delete_budget_ms", 15000), "before_count": before_count},
                url=base_test.page.url,
            )

    def _verify_deleted(self, criteria: Dict[str, str], *, before_count: int) -> None:
        table = self.context.base_test.table_utils
        wait_cfg = test_config.WAIT

        def _row_absent() -> bool:
            return table.find_row(criteria, contains=True, limit=wait_cfg.get("find_row_limit", 20), timeout_ms=0) is None

        def _count_decreased() -> bool:
            return table.row_count() <= max(before_count - 1, 0)

        ok = self.context.base_test.waiter.wait_with_budget(
            wait_cfg.get("delete_verify_timeout_ms", 12000),
            checks=[
                ("row_absent", _row_absent, {"criteria": criteria}),
                ("count_decreased", _count_decreased, {"before": before_count}),
                ("table_ready", self.context.base_test.waiter.try_table_ready, {"selector": "table_root"}),
            ],
            poll_ms=200,
            fast_ms=wait_cfg.get("fast_timeout_ms", 1500),
            reason="删除后验证目标行不存在",
            name="wait.delete.verify_absent",
            detail={"criteria": criteria},
        )
        if not ok:
            rows_preview = table.get_rows(limit=5)
            pagination = self._pagination_snapshot()
            raise AssertionFailedError(
                "删除后仍存在目标行",
                code="DELETE_VERIFY_FAILED",
                context={
                    "criteria": criteria,
                    "rows_preview": rows_preview[:5],
                    "pagination": pagination,
                    "before_count": before_count,
                    "after_count": table.row_count(),
                },
                url=self.context.base_test.page.url,
            )

    def _pagination_snapshot(self) -> Dict[str, Any]:
        page = self.context.base_test.page
        pagination = {"text": "", "current": "", "total": ""}
        try:
            locator = page.locator(".el-pagination, .vxe-pager, .ant-pagination")
            if locator.count() > 0:
                pagination["text"] = " ".join(locator.first.all_text_contents()).strip()
                current = locator.first.locator(".is-active, .active, .ant-pagination-item-active")
                if current.count() > 0:
                    pagination["current"] = (current.first.text_content() or "").strip()
        except Exception:
            pass
        return pagination

    # ---------------- helpers ----------------

    def _row_locator(self, row_index: int):
        table = self.context.base_test.table_utils
        body_rows = getattr(table, "_body_rows", None)
        if callable(body_rows):
            return body_rows().nth(row_index)
        return self.context.base_test.page.locator("table tbody tr").nth(row_index)

    def _build_criteria_from_row(self, row: Dict[str, Any]) -> Dict[str, str]:
        for key, value in (row or {}).items():
            if value in (None, ""):
                continue
            if _matches_pattern(key):
                return {key: str(value)}
        for key, value in (row or {}).items():
            if value not in (None, ""):
                return {key: str(value)}
        first_key = next(iter(row))
        return {first_key: str(row[first_key])}


__all__ = ["DeleteStage"]
