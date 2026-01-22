from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from playwright.sync_api import Locator

from utils.data.permission import PageSpec
from utils.logger import get_logger
from utils.ui.asserts.table_asserts import normalize_table_value
from utils.ui.form_utils import ControlType

logger = get_logger("SmokeFlow")


@dataclass
class SmokePageResult:
    page: str
    menu_path: List[str]
    query_path: Optional[str]
    declared_actions: List[str]
    display_name: str
    capabilities: Dict[str, bool]       # UI 探测到的能力开关
    generated_data: Dict[str, Any]
    fields: Dict[str, List[str]]
    executed: List[str]
    soft_fails: List[str]
    errors: List[str]
    query_check: Dict[str, Any]


class SmokeFlow:
    """
    依赖 BaseTest（最终形态）提供的注入对象：
      - page / finder / waiter / dialog_utils / form_utils / query_panel / table_utils / notification / report_ctx
      - BaseTest.navigate_to(...)
      - BaseTest.submit_dialog(...)
    """

    def __init__(self, base_test):
        self.t = base_test

    def _pick_row_criteria(self, filled: Dict[str, Any]) -> Dict[str, str]:
        # 优先编码/名称/单号，否则取第一个字段
        keys = list(filled.keys())
        pri = [k for k in keys if any(x in k for x in ["编码", "名称", "单号", "编号"])]
        use = pri[:2] if pri else keys[:1]
        crit: Dict[str, str] = {}
        for k in use:
            v = filled.get(k)
            if v is None or v == "":
                continue
            crit[k] = str(v)
        return crit

    def _gen_value(self, label: str) -> str:
        # 避免重复（很多页面“名称/编码”唯一）
        suffix = datetime.now().strftime("%H%M%S")
        return f"auto_{label}_{suffix}"

    def _open_dialog_and_fill(self) -> Dict[str, Any]:
        d = self.t.dialog_utils.current_root()
        if d is None:
            raise AssertionError("未找到弹窗容器（Dialog root）")

        filled: Dict[str, Any] = {}
        fields = self.t.form_utils.extract_fields(d)
        report_ctx = getattr(self.t, "report_ctx", None)
        for field in fields:
            if field.disabled:
                continue
            try:
                value: Any
                control_type = field.control_type
                if control_type in (ControlType.INPUT, ControlType.JSON_INPUT):
                    value = self._gen_value(field.label)
                elif control_type == ControlType.NUMBER_INPUT:
                    value = 1
                elif control_type == ControlType.DATE_PICKER:
                    value = datetime.now().strftime("%Y-%m-%d")
                elif control_type == ControlType.SWITCH:
                    value = True
                elif control_type in (ControlType.RADIO, ControlType.CHECKBOX):
                    value = "__AUTO_FIRST__"
                elif control_type in (
                    ControlType.SELECT,
                    ControlType.DICT_SELECT,
                    ControlType.TREE_SELECT,
                    ControlType.REMOTE_SELECT,
                ):
                    value = "__AUTO_FIRST__"
                elif control_type == ControlType.UPLOAD:
                    if report_ctx:
                        report_ctx.add_step(
                            "form.fill.skip",
                            {"label": field.label, "control_type": control_type.value, "reason": "upload_skip"},
                        )
                    continue
                else:
                    value = self._gen_value(field.label)

                actual: Any
                item_index = None
                if field.raw_selectors and field.raw_selectors.get("item_index") is not None:
                    try:
                        item_index = int(field.raw_selectors["item_index"])
                    except (TypeError, ValueError):
                        item_index = None

                if item_index is not None:
                    items = d.locator(".el-form-item:visible, .ant-form-item:visible, .form-item:visible")
                    if items.count() > item_index:
                        item = items.nth(item_index)
                        content = item.locator(
                            ".el-form-item__content, .ant-form-item-control, .form-item__content"
                        )
                        if content.count() > 0:
                            actual = self.t.form_utils.fill_content(
                                content.first,
                                value,
                                control_type=control_type,
                            )
                        else:
                            actual = self.t.form_utils.fill(d, field.label, value, strict=False)
                    else:
                        actual = self.t.form_utils.fill(d, field.label, value, strict=False)
                else:
                    actual = self.t.form_utils.fill(d, field.label, value, strict=False)
                filled[field.label] = actual
                if report_ctx:
                    report_ctx.add_step(
                        "form.fill.result",
                        {"label": field.label, "control_type": control_type.value, "value": actual},
                    )
            except Exception as exc:
                if report_ctx:
                    report_ctx.add_step(
                        "form.fill.result",
                        {
                            "label": field.label,
                            "control_type": field.control_type.value,
                            "value": "",
                            "error": str(exc),
                        },
                    )
                # 不做强行中断：某些字段可能是纯展示/复杂控件，允许跳过
                continue

        if not filled:
            raise AssertionError("无法生成表单数据（可填字段为空或全部填充失败）")

        return filled

    def _resolve_item_content(self, dialog: Locator, field) -> Optional[Locator]:
        item_index = None
        if field.raw_selectors and field.raw_selectors.get("item_index") is not None:
            try:
                item_index = int(field.raw_selectors["item_index"])
            except (TypeError, ValueError):
                item_index = None
        if item_index is None:
            return None
        items = dialog.locator(".el-form-item:visible, .ant-form-item:visible, .form-item:visible")
        if items.count() <= item_index:
            return None
        item = items.nth(item_index)
        content = item.locator(".el-form-item__content, .ant-form-item-control, .form-item__content")
        if content.count() == 0:
            return None
        return content.first

    def _pick_edit_fields(self, metas: List) -> List:
        avoid_tokens = ["编码", "编号", "单号"]
        prefer_tokens = ["名称", "简称", "备注", "状态"]

        def _is_avoid(label: str) -> bool:
            return any(token in label for token in avoid_tokens)

        def _priority(label: str) -> int:
            return 0 if any(token in label for token in prefer_tokens) else 1

        candidates = [m for m in metas if not m.disabled and not _is_avoid(m.label)]
        return sorted(candidates, key=lambda m: (_priority(m.label), m.label))

    def _gen_edit_value(self, field, current: Any) -> Any:
        control_type = field.control_type
        if control_type in (ControlType.INPUT, ControlType.JSON_INPUT):
            return f"auto_edit_{field.label}_{datetime.now().strftime('%H%M%S')}"
        if control_type == ControlType.NUMBER_INPUT:
            try:
                return int(current) + 1
            except Exception:
                return 2
        if control_type == ControlType.DATE_PICKER:
            return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        if control_type == ControlType.SWITCH:
            if isinstance(current, bool):
                return not current
            text = str(current).strip().lower()
            truthy = {"true", "1", "yes", "y", "on", "开", "开启", "启用"}
            return text not in truthy
        if control_type in (
            ControlType.RADIO,
            ControlType.CHECKBOX,
            ControlType.SELECT,
            ControlType.DICT_SELECT,
            ControlType.TREE_SELECT,
            ControlType.REMOTE_SELECT,
        ):
            return "__AUTO_DIFF__"
        if control_type == ControlType.UPLOAD:
            return None
        return f"auto_edit_{field.label}_{datetime.now().strftime('%H%M%S')}"

    def _open_edit_dialog_and_change(self, dialog: Locator) -> Dict[str, Any]:
        metas = self.t.form_utils.extract_fields(dialog)
        report_ctx = getattr(self.t, "report_ctx", None)
        candidates = self._pick_edit_fields(metas)
        changed: Dict[str, Any] = {}
        changed_count = 0

        for field in candidates:
            content = self._resolve_item_content(dialog, field)
            current = None
            try:
                if content is not None:
                    current = self.t.form_utils._adapter(field.control_type).get(content)
                else:
                    current = self.t.form_utils.get(dialog, field.label, strict=False)
            except Exception:
                current = None

            value = self._gen_edit_value(field, current)
            if value is None:
                if report_ctx:
                    report_ctx.add_step(
                        "edit.fill.skip",
                        {"label": field.label, "control_type": field.control_type.value, "reason": "upload_skip"},
                    )
                continue

            try:
                if content is not None:
                    actual = self.t.form_utils.fill_content(
                        content,
                        value,
                        control_type=field.control_type,
                    )
                else:
                    actual = self.t.form_utils.fill(dialog, field.label, value, strict=False)
            except Exception as exc:
                if report_ctx:
                    report_ctx.add_step(
                        "edit.fill",
                        {
                            "label": field.label,
                            "control_type": field.control_type.value,
                            "error": str(exc),
                        },
                    )
                continue

            changed[field.label] = actual
            if normalize_table_value(actual) != normalize_table_value(current):
                changed_count += 1
            if report_ctx:
                report_ctx.add_step(
                    "edit.fill",
                    {
                        "label": field.label,
                        "control_type": field.control_type.value,
                        "value": actual,
                        "previous": current,
                    },
                )
            if changed_count >= 1:
                break

        if changed_count == 0:
            raise AssertionError("未能修改任何字段，编辑无效")
        return changed

    def _assert_edit_effect(self, changed: Dict[str, Any], criteria: Dict[str, str]) -> Tuple[bool, str]:
        idx = self.t.table_utils.find_row(criteria)
        if idx is None:
            return False, f"编辑后未找到行: {criteria}"

        for label, value in changed.items():
            try:
                rows = self.t.table_utils.get_rows(limit=5, columns=[label])
                if rows:
                    cell_value = normalize_table_value(rows[0].get(label, ""))
                    expected = normalize_table_value(value)
                    if expected and expected in cell_value:
                        return True, f"表格校验通过: {label}"
                    return False, f"表格校验失败: {label}"
            except Exception:
                pass

            try:
                if self.t.finder.exists("查询", by="text", root=self.t.query_panel.root()):
                    self.t.query_panel.set(label, value)
                    self.t.query_panel.submit("查询")
                    self.t.waiter.refresh_complete(timeout_ms=20000)
                    result_rows = self.t.table_utils.get_rows(limit=1)
                    if result_rows:
                        return True, f"查询校验通过: {label}"
                    return False, f"查询校验失败: {label}"
            except Exception:
                continue
            finally:
                try:
                    if self.t.finder.exists("重置", by="text", root=self.t.query_panel.root()):
                        self.t.query_panel.reset("重置")
                        self.t.waiter.refresh_complete(timeout_ms=20000)
                except Exception:
                    pass

        return False, "未找到可校验字段"

    def _ensure_edit_change(self, dialog: Locator, filled: Dict[str, Any]) -> Dict[str, Any]:
        # 编辑必须产生变化，否则后端可能忽略更新
        for label, value in list(filled.items()):
            if isinstance(value, str) and value:
                new_value = self._gen_value(label)
                self.t.form_utils.fill(dialog, label, new_value, strict=False)
                filled[label] = new_value
                break
        return filled

    def _assert_row_exists(self, criteria: Dict[str, str]) -> int:
        idx = self.t.table_utils.find_row(criteria)
        assert idx is not None, f"新增后未在表格找到行: {criteria}"
        return idx

    def _click_row_action(self, row_index: int, action: str) -> None:
        # 先尝试 data-test（行内）
        try:
            rows = self.t.page.locator(
                "xpath=//tr[contains(@class,'vxe-body--row') or contains(@class,'el-table__row') or ./td]"
            ).all()
            if 0 <= row_index < len(rows):
                row = rows[row_index]
                dt = "edit" if action == "编辑" else "delete"
                btn = row.locator(f"[data-test='{dt}']").first
                if btn.count() > 0 and btn.is_visible():
                    btn.click()
                    return
        except Exception:
            pass

        # fallback：统一走 TableUtils 行内按钮点击
        self.t.table_utils.click_action_in_row(row_index, action_text=action)

    def _page_backend_error(self) -> str:
        # 页面请求报错：优先抓 notification error（短等待，不阻塞）
        try:
            return self.t.notification.wait_error(timeout_ms=1200) or ""
        except Exception:
            return ""

    def _ensure_page_ready(self) -> None:
        # 语义等待：页面可交互 + loading 消失 +（可选）table ready
        try:
            self.t.waiter.page_ready(timeout_ms=15000)
        except Exception:
            pass
        try:
            self.t.waiter.loading_gone(timeout_ms=12000)
        except Exception:
            pass
        try:
            self.t.waiter.table_ready(timeout_ms=12000)
        except Exception:
            pass

    def run_page(self, spec: PageSpec, soft_fail: bool = True) -> SmokePageResult:
        executed: List[str] = []
        soft_fails: List[str] = []
        errors: List[str] = []
        generated_data: Dict[str, Any] = {}
        fields: Dict[str, List[str]] = {"form": [], "table": [], "query": []}
        capabilities: Dict[str, bool] = {}
        query_check: Dict[str, Any] = {}
        report_ctx = getattr(self.t, "report_ctx", None)

        page_name = " > ".join(spec.menu_path)

        # 1) 导航
        ok = self.t.navigate_to(spec.menu_path, query_path=spec.query_path)
        if not ok:
            errors.append("导航失败")
            return SmokePageResult(
                page=page_name,
                menu_path=list(spec.menu_path),
                query_path=spec.query_path,
                declared_actions=spec.actions,
                display_name=page_name,
                capabilities=capabilities,
                generated_data=generated_data,
                fields=fields,
                executed=executed,
                soft_fails=soft_fails,
                errors=errors,
                query_check=query_check,
            )

        self._ensure_page_ready()

        # 页面后端报错（若存在直接记为 error，避免后续 CRUD 误判）
        err = self._page_backend_error()
        if err:
            errors.append(f"页面后端错误提示: {err}")
            return SmokePageResult(
                page=page_name,
                menu_path=list(spec.menu_path),
                query_path=spec.query_path,
                declared_actions=spec.actions,
                display_name=page_name,
                capabilities=capabilities,
                generated_data=generated_data,
                fields=fields,
                executed=executed,
                soft_fails=soft_fails,
                errors=errors,
                query_check=query_check,
            )

        # 2) 探测（capabilities 一律用 dict）
        capabilities = {
            "query": self.t.finder.exists("查询", by="text"),
            "reset": self.t.finder.exists("重置", by="text"),
            "create": self.t.finder.exists("新增", by="text"),
            "delete_batch": self.t.finder.exists("批量删除", by="text"),
            "delete": self.t.finder.exists("删除", by="text"),
            # update/delete_row 这里不盲猜 True，避免误报：靠实际动作点击来验证
            "update": True,
            "delete_row": True,
        }

        # 3) 查询字段抽取（声明有“查询”动作才做）
        if spec.has_action("查询"):
            # 统一初始化，保证后续不管走哪条分支都有结果可落地
            query_check = {
                "query_fields": [],  # List[{"label":..., "control_type":...}]
                "sample_fill": {},  # Dict[label, value]
                "passed": False,
                "error": "",
            }

            # 1) 能力探测：声明有查询但 UI 探测不到
            if not capabilities.get("query"):
                msg = "声明有查询权限，但 UI 未探测到“查询”按钮"
                query_check["error"] = msg
                (soft_fails if soft_fail else errors).append(msg)
                if report_ctx:
                    report_ctx.add_step("query.assert", {"result": "skip", "error": msg})

            else:
                # 2) 抽取查询字段元信息
                try:
                    titles = self.t.query_panel.get_query_titles()
                    query_check["query_fields"] = titles

                    # fields["query"] 只存 label 字符串（SmokePageResult.fields 的类型约束就是 List[str]）
                    fields["query"].extend([t["label"] for t in titles])

                    executed.append("query_meta")
                    if report_ctx:
                        report_ctx.add_step("query.meta", {"fields": titles})

                except Exception as e:
                    msg = f"查询字段抽取失败: {e}"
                    query_check["error"] = msg
                    soft_fails.append(msg)
                    if report_ctx:
                        report_ctx.add_step("query.meta", {"result": "fail", "error": msg})

                # 3) 如果有字段，执行抽样回填 + 查询校验
                if query_check["query_fields"]:
                    try:
                        labels = [t["label"] for t in query_check["query_fields"]]
                        records = self.t.query_panel.fill_and_assert(
                            labels,
                            table=self.t.table_utils,
                            timeout_ms=30000,
                        )
                        query_check["records"] = records
                        query_check["passed"] = any(r.get("passed") for r in records)
                        failed_records = [
                            r for r in records if r.get("error") or not r.get("passed", False)
                        ]
                        if failed_records:
                            soft_fails.append(f"查询字段校验失败数: {len(failed_records)}")

                    except Exception as e:
                        msg = f"查询失败: {e}"
                        query_check["error"] = msg
                        soft_fails.append(msg)
                        if report_ctx:
                            report_ctx.add_step("query.assert", {"result": "fail", "error": msg})

                    finally:
                        # 3.3 清理：尽量重置，避免污染后续动作
                        try:
                            if self.t.finder.exists("重置", by="text", root=self.t.query_panel.root()):
                                self.t.query_panel.reset("重置")
                                self.t.waiter.refresh_complete(timeout_ms=20000)
                        except Exception:
                            pass

                else:
                    # 4) 字段为空，但没有错误信息时给出明确原因
                    if not query_check["error"]:
                        msg = "查询字段为空，无法执行查询"
                        query_check["error"] = msg
                        if msg not in soft_fails:
                            soft_fails.append(msg)
                        if report_ctx:
                            report_ctx.add_step("query.assert", {"result": "skip", "error": msg})

        # 4) 新增
        created_criteria: Optional[Dict[str, str]] = None
        created_row_index: Optional[int] = None

        if spec.has_action("新增"):
            if not capabilities["create"]:
                msg = "声明有新增权限，但 UI 未探测到“新增”按钮"
                (soft_fails if soft_fail else errors).append(msg)
            else:
                try:
                    self.t.finder.button("新增").click()
                    filled = self._open_dialog_and_fill()

                    ok2, msg2 = self.t.submit_dialog(title="新增", wait_refresh=True)
                    assert ok2, msg2

                    err_msg = self.t.notification.wait_error(timeout_ms=2000)
                    if err_msg:
                        raise AssertionError(f"新增后错误提示: {err_msg}")

                    # 刷新/表格稳定
                    try:
                        self.t.waiter.refresh_complete(timeout_ms=20000)
                    except Exception:
                        pass
                    self._ensure_page_ready()

                    criteria = self._pick_row_criteria(filled)
                    created_row_index = self._assert_row_exists(criteria)
                    created_criteria = criteria
                    generated_data.update(filled)
                    fields["form"].extend([k for k in filled.keys() if k])

                    executed.append("create")
                    if report_ctx:
                        report_ctx.add_step(
                            "smoke.create",
                            {"result": "pass", "criteria": criteria, "filled": filled},
                        )
                except Exception as e:
                    errors.append(f"新增失败: {e}")
                    if report_ctx:
                        report_ctx.add_step("smoke.create", {"result": "fail", "error": str(e)})

        # 5) 编辑（仅在新增成功且声明有编辑时做）
        if spec.has_action("编辑") and created_row_index is not None:
            try:
                self._click_row_action(created_row_index, "编辑")
                if report_ctx:
                    report_ctx.add_step("edit.open", {"row_index": created_row_index})

                dialog = self.t.dialog_utils.current_root()
                if dialog is None:
                    raise AssertionError("未找到编辑弹窗")

                changed = self._open_edit_dialog_and_change(dialog)
                generated_data.update({f"edit_{k}": v for k, v in changed.items()})
                fields["form"].extend([k for k in changed.keys() if k])

                ok3, msg3 = self.t.submit_dialog(title="编辑", wait_refresh=True)
                assert ok3, msg3

                err_msg = self.t.notification.wait_error(timeout_ms=2000)
                if err_msg:
                    raise AssertionError(f"编辑后错误提示: {err_msg}")

                try:
                    self.t.waiter.refresh_complete(timeout_ms=20000)
                except Exception:
                    pass
                self._ensure_page_ready()

                # 强断言：至少仍能定位到该行（不丢失）
                if created_criteria:
                    self._assert_row_exists(created_criteria)

                assert_ok = True
                assert_msg = ""
                if created_criteria:
                    assert_ok, assert_msg = self._assert_edit_effect(changed, created_criteria)
                if not assert_ok:
                    soft_fails.append(f"编辑校验失败: {assert_msg}")
                if report_ctx:
                    report_ctx.add_step(
                        "edit.assert",
                        {"result": "pass" if assert_ok else "fail", "detail": assert_msg},
                    )

                executed.append("update")
                if report_ctx:
                    report_ctx.add_step("edit.submit", {"result": "pass"})
            except Exception as e:
                errors.append(f"编辑失败: {e}")
                if report_ctx:
                    report_ctx.add_step("edit.submit", {"result": "fail", "error": str(e)})

        # 6) 删除（批量删除优先；仅在新增成功且声明删除时做）
        if spec.has_action("删除", "批量删除") and created_row_index is not None and created_criteria:
            if not capabilities["delete_batch"]:
                msg = "声明有删除权限，但 UI 未探测到“批量删除”按钮"
                (soft_fails if soft_fail else errors).append(msg)
            else:
                try:
                    row_index = self.t.table_utils.find_row(created_criteria)
                    assert row_index is not None, "删除前未找到行"
                    self.t.table_utils.click_row(row_index)

                    # 直接用 finder.button（不再依赖 BaseTest._find_button 这类不存在的方法）
                    self.t.finder.button("批量删除").click()

                    # 二次确认（如果有）
                    try:
                        self.t.dialog_utils.confirm()
                    except Exception:
                        pass

                    try:
                        self.t.waiter.refresh_complete(timeout_ms=20000)
                    except Exception:
                        pass
                    self._ensure_page_ready()

                    idx2 = self.t.table_utils.find_row(created_criteria)
                    assert idx2 is None, f"删除后仍能找到行: {created_criteria}"

                    executed.append("delete")
                except Exception as e:
                    errors.append(f"删除失败: {e}")

        return SmokePageResult(
            page=page_name,
            menu_path=list(spec.menu_path),
            query_path=spec.query_path,
            declared_actions=spec.actions,
            display_name=page_name,
            capabilities=capabilities,
            generated_data=generated_data,
            fields=fields,
            executed=executed,
            soft_fails=soft_fails,
            errors=errors,
            query_check=query_check,
        )
