from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from playwright.sync_api import Locator

from utils.data.permission import PageSpec
from utils.logger import get_logger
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
    stage_records: List[Dict[str, Any]]
    result_summary: Dict[str, Any]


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

    def _reason_from_message(self, message: str) -> str:
        lower = message.lower()
        if "权限" in message or "permission" in lower:
            return "PERMISSION_MISMATCH"
        if "超时" in message or "timeout" in lower:
            return "WAIT_TIMEOUT"
        if "弹窗" in message or "dialog" in lower:
            return "DIALOG_NOT_APPEAR"
        if "列" in message:
            return "COLUMN_MISALIGN"
        if "字段" in message and "表格" in message:
            return "FIELD_MAPPING_FAIL"
        if "后端" in message or "toast" in lower:
            return "BACKEND_ERROR_TOAST"
        if "导航" in message or "navigate" in lower:
            return "NAVIGATE_FAIL"
        return "UNEXPECTED_EXCEPTION"

    def _primary_keys(self, data: Dict[str, Any]) -> Dict[str, Any]:
        keys = list(data.keys())
        pri = [k for k in keys if any(x in k for x in ["编码", "名称", "单号", "编号"])]
        selected = pri[:3] if pri else keys[:3]
        return {k: data[k] for k in selected if k in data}

    def _record_stage(
        self,
        records: List[Dict[str, Any]],
        stage: str,
        status: str,
        summary: str,
        *,
        error: Optional[Dict[str, Any]] = None,
        evidence: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> None:
        payload = {
            "stage": stage,
            "status": status,
            "summary": summary,
            "evidence": evidence
            or {"screenshots": [], "table_snapshots": 0, "notifications": 0},
            "data": data,
            "error": error,
        }
        records.append({k: v for k, v in payload.items() if v not in (None, "")})

    def _create_row(self) -> tuple[Dict[str, str], Dict[str, Any], int]:
        self.t.finder.button("新增").click()
        filled = self._open_dialog_and_fill()

        ok2, msg2 = self.t.submit_dialog(title="新增", wait_refresh=True)
        assert ok2, msg2

        err_msg = self.t.notification.wait_error(timeout_ms=2000)
        if err_msg:
            raise AssertionError(f"新增后错误提示: {err_msg}")

        try:
            self.t.waiter.refresh_complete(timeout_ms=20000)
        except Exception:
            pass
        self._ensure_page_ready()

        criteria = self._pick_row_criteria(filled)
        row_index = self._assert_row_exists(criteria)
        return criteria, filled, row_index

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
        return self.run_action(spec, action="ALL", soft_fail=soft_fail)

    def run_action(self, spec: PageSpec, action: str, soft_fail: bool = True) -> SmokePageResult:
        executed: List[str] = []
        soft_fails: List[str] = []
        errors: List[str] = []
        generated_data: Dict[str, Any] = {}
        fields: Dict[str, List[str]] = {"form": [], "table": [], "query": []}
        capabilities: Dict[str, bool] = {}
        query_check: Dict[str, Any] = {}
        report_ctx = getattr(self.t, "report_ctx", None)
        stage_records: List[Dict[str, Any]] = []

        page_name = " > ".join(spec.menu_path)
        normalized_action = action.upper() if action else "ALL"
        declared_actions = [normalized_action] if normalized_action != "ALL" else spec.actions

        # 1) 导航
        ok = self.t.navigate_to(spec.menu_path, query_path=spec.query_path)
        if not ok:
            errors.append("导航失败")
            self._record_stage(
                stage_records,
                "NAVIGATE",
                "FAILED",
                "navigation failed",
                error={"reason_code": "NAVIGATE_FAIL", "message": "导航失败"},
            )
            if report_ctx:
                report_ctx.stage_records = list(stage_records)
            return SmokePageResult(
                page=page_name,
                menu_path=list(spec.menu_path),
                query_path=spec.query_path,
                declared_actions=declared_actions,
                display_name=page_name,
                capabilities=capabilities,
                generated_data=generated_data,
                fields=fields,
                executed=executed,
                soft_fails=soft_fails,
                errors=errors,
                query_check=query_check,
                stage_records=stage_records,
                result_summary={},
            )
        self._record_stage(stage_records, "NAVIGATE", "PASSED", "navigation ok")

        self._ensure_page_ready()

        # 页面后端报错（若存在直接记为 error，避免后续 CRUD 误判）
        err = self._page_backend_error()
        if err:
            errors.append(f"页面后端错误提示: {err}")
            self._record_stage(
                stage_records,
                "VERIFY",
                "FAILED",
                "backend error toast",
                error={"reason_code": "BACKEND_ERROR_TOAST", "message": err},
            )
            if report_ctx:
                report_ctx.stage_records = list(stage_records)
            return SmokePageResult(
                page=page_name,
                menu_path=list(spec.menu_path),
                query_path=spec.query_path,
                declared_actions=declared_actions,
                display_name=page_name,
                capabilities=capabilities,
                generated_data=generated_data,
                fields=fields,
                executed=executed,
                soft_fails=soft_fails,
                errors=errors,
                query_check=query_check,
                stage_records=stage_records,
                result_summary={},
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
        self._record_stage(stage_records, "PROBE", "PASSED", "capabilities probed")

        # 3) 查询字段抽取（声明有“查询”动作才做）
        should_query = normalized_action in {"ALL", "QUERY", "CREATE", "UPDATE", "DELETE"}
        if should_query:
            # 统一初始化，保证后续不管走哪条分支都有结果可落地
            query_check = {
                "query_fields": [],
                "sample_fill": {},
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
                self._record_stage(
                    stage_records,
                    "QUERY_META",
                    "SKIPPED",
                    msg,
                    error={"reason_code": "PERMISSION_MISMATCH", "message": msg},
                )

            else:
                # 2) 抽取查询字段元信息
                try:
                    titles = self.t.query_panel.get_query_titles()
                    query_check["query_fields"] = titles

                    # fields["query"] 只存 label 字符串（SmokePageResult.fields 的类型约束就是 List[str]）
                    fields["query"].extend([t["label"] for t in titles])

                    executed.append("QUERY")
                    if report_ctx:
                        report_ctx.add_step("获取到的查询框字段及类型", {"fields": titles})
                    self._record_stage(
                        stage_records,
                        "QUERY_META",
                        "PASSED",
                        f"query fields={len(titles)}",
                    )

                except Exception as e:
                    msg = f"查询字段抽取失败: {e}"
                    query_check["error"] = msg
                    soft_fails.append(msg)
                    if report_ctx:
                        report_ctx.add_step("query.meta", {"result": "fail", "error": msg})
                    self._record_stage(
                        stage_records,
                        "QUERY_META",
                        "FAILED",
                        msg,
                        error={"reason_code": "QUERY_CONSISTENCY_FAILED", "message": msg},
                    )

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
                        status = "PASSED" if query_check.get("passed") else "FAILED"
                        self._record_stage(
                            stage_records,
                            "QUERY_ASSERT",
                            status,
                            f"query check passed={query_check.get('passed')}",
                            error=None if status == "PASSED" else {
                                "reason_code": "QUERY_CONSISTENCY_FAILED",
                                "message": "查询字段校验失败",
                            },
                        )

                    except Exception as e:
                        msg = f"查询失败: {e}"
                        query_check["error"] = msg
                        soft_fails.append(msg)
                        if report_ctx:
                            report_ctx.add_step("query.assert", {"result": "fail", "error": msg})
                        self._record_stage(
                            stage_records,
                            "QUERY_ASSERT",
                            "FAILED",
                            msg,
                            error={"reason_code": "QUERY_CONSISTENCY_FAILED", "message": msg},
                        )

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
                        self._record_stage(
                            stage_records,
                            "QUERY_ASSERT",
                            "SKIPPED",
                            msg,
                            error={"reason_code": "QUERY_CONSISTENCY_FAILED", "message": msg},
                        )
        else:
            self._record_stage(stage_records, "QUERY_META", "SKIPPED", "query not declared")
            self._record_stage(stage_records, "QUERY_ASSERT", "SKIPPED", "query not declared")

        # 4) 新增
        created_criteria: Optional[Dict[str, str]] = None
        created_row_index: Optional[int] = None

        if normalized_action in {"ALL", "CREATE"}:
            if not capabilities["create"]:
                msg = "声明有新增权限，但 UI 未探测到“新增”按钮"
                (soft_fails if soft_fail else errors).append(msg)
                self._record_stage(
                    stage_records,
                    "CREATE",
                    "SKIPPED",
                    msg,
                    error={"reason_code": "PERMISSION_MISMATCH", "message": msg},
                )
            else:
                try:
                    criteria, filled, created_row_index = self._create_row()
                    created_criteria = criteria
                    generated_data.update(filled)
                    fields["form"].extend([k for k in filled.keys() if k])

                    executed.append("CREATE")
                    if report_ctx:
                        report_ctx.add_step(
                            "smoke.create",
                            {"result": "pass", "criteria": criteria, "filled": filled},
                        )
                    self._record_stage(
                        stage_records,
                        "CREATE",
                        "PASSED",
                        "create ok",
                        data={"criteria": criteria},
                    )
                except Exception as e:
                    errors.append(f"新增失败: {e}")
                    if report_ctx:
                        report_ctx.add_step("smoke.create", {"result": "fail", "error": str(e)})
                    self._record_stage(
                        stage_records,
                        "CREATE",
                        "FAILED",
                        f"create failed: {e}",
                        error={"reason_code": "UNEXPECTED_EXCEPTION", "message": str(e)},
                    )
        else:
            self._record_stage(stage_records, "CREATE", "SKIPPED", "create not declared")

        if normalized_action in {"UPDATE"}:
            if not capabilities.get("update", True):
                msg = "声明有编辑权限，但 UI 未探测到编辑入口"
                (soft_fails if soft_fail else errors).append(msg)
                self._record_stage(
                    stage_records,
                    "UPDATE",
                    "SKIPPED",
                    msg,
                    error={"reason_code": "PERMISSION_MISMATCH", "message": msg},
                )
            else:
                try:
                    if created_row_index is None or created_criteria is None:
                        created_criteria, filled, created_row_index = self._create_row()
                        generated_data.update(filled)
                        fields["form"].extend([k for k in filled.keys() if k])
                    self._click_row_action(created_row_index, "编辑")
                    filled2 = self._open_dialog_and_fill()
                    dialog = self.t.dialog_utils.current_root()
                    if dialog:
                        filled2 = self._ensure_edit_change(dialog, filled2)
                    generated_data.update({f"edit_{k}": v for k, v in filled2.items()})
                    fields["form"].extend([k for k in filled2.keys() if k])
                    ok3, msg3 = self.t.submit_dialog(title="编辑", wait_refresh=True)
                    assert ok3, msg3
                    try:
                        self.t.waiter.refresh_complete(timeout_ms=20000)
                    except Exception:
                        pass
                    self._ensure_page_ready()
                    if created_criteria:
                        self._assert_row_exists(created_criteria)
                    executed.append("UPDATE")
                    self._record_stage(stage_records, "UPDATE", "PASSED", "update ok")
                except Exception as e:
                    errors.append(f"编辑失败: {e}")
                    self._record_stage(
                        stage_records,
                        "UPDATE",
                        "FAILED",
                        f"update failed: {e}",
                        error={"reason_code": "UNEXPECTED_EXCEPTION", "message": str(e)},
                    )
        elif normalized_action == "ALL" and spec.has_action("编辑"):
            self._record_stage(stage_records, "UPDATE", "SKIPPED", "update not executed")

        if normalized_action in {"DELETE"}:
            if not capabilities.get("delete_batch", False):
                msg = "声明有删除权限，但 UI 未探测到“批量删除”按钮"
                (soft_fails if soft_fail else errors).append(msg)
                self._record_stage(
                    stage_records,
                    "DELETE",
                    "SKIPPED",
                    msg,
                    error={"reason_code": "PERMISSION_MISMATCH", "message": msg},
                )
            else:
                try:
                    if created_criteria is None:
                        created_criteria, filled, created_row_index = self._create_row()
                        generated_data.update(filled)
                        fields["form"].extend([k for k in filled.keys() if k])
                    row_index = self.t.table_utils.find_row(created_criteria)
                    assert row_index is not None, "删除前未找到行"
                    self.t.table_utils.click_row(row_index)
                    self.t.finder.button("批量删除").click()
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
                    executed.append("DELETE")
                    self._record_stage(stage_records, "DELETE", "PASSED", "delete ok")
                except Exception as e:
                    errors.append(f"删除失败: {e}")
                    self._record_stage(
                        stage_records,
                        "DELETE",
                        "FAILED",
                        f"delete failed: {e}",
                        error={"reason_code": "UNEXPECTED_EXCEPTION", "message": str(e)},
                    )
        elif normalized_action == "ALL" and (spec.has_action("删除") or spec.has_action("批量删除")):
            self._record_stage(stage_records, "DELETE", "SKIPPED", "delete not executed")
        self._record_stage(
            stage_records,
            "DONE",
            "FAILED" if errors else "PASSED",
            "finished",
        )

        # # 5) 编辑（仅在新增成功且声明有编辑时做）
        # if spec.has_action("编辑") and created_row_index is not None:
        #     try:
        #         self._click_row_action(created_row_index, "编辑")
        #         filled2 = self._open_dialog_and_fill()
        #         dialog = self.t.dialog_utils.current_root()
        #         if dialog:
        #             filled2 = self._ensure_edit_change(dialog, filled2)
        #
        #         generated_data.update({f"edit_{k}": v for k, v in filled2.items()})
        #         fields["form"].extend([k for k in filled2.keys() if k])
        #
        #         ok3, msg3 = self.t.submit_dialog(title="编辑", wait_refresh=True)
        #         assert ok3, msg3
        #
        #         try:
        #             self.t.waiter.refresh_complete(timeout_ms=20000)
        #         except Exception:
        #             pass
        #         self._ensure_page_ready()
        #
        #         # 强断言：至少仍能定位到该行（不丢失）
        #         if created_criteria:
        #             self._assert_row_exists(created_criteria)
        #
        #         executed.append("update")
        #     except Exception as e:
        #         errors.append(f"编辑失败: {e}")
        #
        # # 6) 删除（批量删除优先；仅在新增成功且声明删除时做）
        # if spec.has_action("删除", "批量删除") and created_row_index is not None and created_criteria:
        #     if not capabilities["delete_batch"]:
        #         msg = "声明有删除权限，但 UI 未探测到“批量删除”按钮"
        #         (soft_fails if soft_fail else errors).append(msg)
        #     else:
        #         try:
        #             row_index = self.t.table_utils.find_row(created_criteria)
        #             assert row_index is not None, "删除前未找到行"
        #             self.t.table_utils.click_row(row_index)
        #
        #             # 直接用 finder.button（不再依赖 BaseTest._find_button 这类不存在的方法）
        #             self.t.finder.button("批量删除").click()
        #
        #             # 二次确认（如果有）
        #             try:
        #                 self.t.dialog_utils.confirm()
        #             except Exception:
        #                 pass
        #
        #             try:
        #                 self.t.waiter.refresh_complete(timeout_ms=20000)
        #             except Exception:
        #                 pass
        #             self._ensure_page_ready()
        #
        #             idx2 = self.t.table_utils.find_row(created_criteria)
        #             assert idx2 is None, f"删除后仍能找到行: {created_criteria}"
        #
        #             executed.append("delete")
        #         except Exception as e:
        #             errors.append(f"删除失败: {e}")

        result_summary: Dict[str, Any] = {}
        if report_ctx:
            error_message = errors[-1] if errors else ""
            reason_code = self._reason_from_message(error_message) if errors else "NONE"
            status = "FAILED" if errors else ("SOFT_FAIL" if soft_fails else "PASSED")
            last_stage = next(
                (rec.get("stage") for rec in reversed(stage_records) if rec.get("status") == "FAILED"),
                "DONE",
            )
            checks = {
                "crud": report_ctx._crud_metrics(),
                "query_check": report_ctx._normalize_checks({"query_check": query_check}).get("query_check", {}),
            }
            repro = {
                "query_path": spec.query_path or "",
                "url": getattr(self.t.page, "url", ""),
                "criteria": created_criteria or {},
                "primary_keys": self._primary_keys(generated_data),
            }
            report_ctx.stage_records = list(stage_records)
            report_ctx.set_result(
                status=status,
                stage=last_stage,
                reason_code=reason_code,
                message=str(error_message)[:120] if error_message else "OK",
                checks=checks,
                repro=repro,
            )
            result_summary = {
                "status": status,
                "stage": last_stage,
                "reason_code": reason_code,
                "message": str(error_message)[:120] if error_message else "OK",
                "checks": checks,
                "repro": repro,
            }

        return SmokePageResult(
            page=page_name,
            menu_path=list(spec.menu_path),
            query_path=spec.query_path,
            declared_actions=declared_actions,
            display_name=page_name,
            capabilities=capabilities,
            generated_data=generated_data,
            fields=fields,
            executed=executed,
            soft_fails=soft_fails,
            errors=errors,
            query_check=query_check,
            stage_records=stage_records,
            result_summary=result_summary,
        )
