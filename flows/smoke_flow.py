from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional, Sequence

from playwright.sync_api import Locator

from utils.data.permission import PageSpec
from utils.helpers import UIAutomationError
from utils.logger import get_logger
from utils.ui.form_utils import ControlType

logger = get_logger("SmokeFlow")


ACTION_ALIASES = {
    "查询": "QUERY",
    "新增": "CREATE",
    "创建": "CREATE",
    "编辑": "UPDATE",
    "更新": "UPDATE",
    "删除": "DELETE",
    "批量删除": "DELETE",
    "导入": "IMPORT",
    "导出": "EXPORT",
}


REASON_CODES = {
    "NAVIGATION_FAILED": "NAVIGATION_FAILED",
    "NAVIGATION_EXCEPTION": "NAVIGATION_EXCEPTION",
    "PAGE_BACKEND_ERROR": "PAGE_BACKEND_ERROR",
    "CAPABILITY_MISSING": "CAPABILITY_MISSING",
    "CAPABILITY_PROBE_FAILED": "CAPABILITY_PROBE_FAILED",
    "ACTION_NOT_IMPLEMENTED": "ACTION_NOT_IMPLEMENTED",
    "QUERY_FAILED": "QUERY_FAILED",
    "CREATE_FAILED": "CREATE_FAILED",
    "CREATE_ASSERT_FAILED": "CREATE_ASSERT_FAILED",
}


@dataclass
class SmokeActionResult:
    page: str
    menu_path: List[str]
    query_path: Optional[str]
    declared_actions: List[str]
    display_name: str
    action_label: str
    action: str
    capabilities: Dict[str, bool]
    generated_data: Dict[str, Any]
    fields: Dict[str, List[str]]
    executed: List[str]
    query_check: Dict[str, Any]
    crud_check: Dict[str, Any]
    final_status: str
    message: str
    criteria: Dict[str, str]
    primary_keys: List[Dict[str, str]]
    stage_records: List[Dict[str, Any]]


class SmokeFlow:
    """
    依赖 BaseTest（最终形态）提供的注入对象：
      - page / finder / waiter / dialog_utils / form_utils / query_panel / table_utils / notification / report_ctx
      - BaseTest.navigate_to(...)
      - BaseTest.submit_dialog(...)
    """

    def __init__(self, base_test):
        self.t = base_test

    # ------------------------- 通用工具 -------------------------
    def _normalize_action(self, action: str) -> str:
        mapped = ACTION_ALIASES.get(action, action)
        return str(mapped or "").upper()

    def _now(self) -> datetime:
        return datetime.now()

    def _iso(self, dt: datetime) -> str:
        return dt.isoformat(timespec="seconds")

    def _elapsed_ms(self, start: datetime, end: datetime) -> int:
        return max(0, int((end - start).total_seconds() * 1000))

    def _artifact_count(self, kind: str) -> int:
        report_ctx = getattr(self.t, "report_ctx", None)
        if not report_ctx:
            return 0
        return sum(1 for a in report_ctx.artifacts if a.get("kind") == kind)

    def _stage_snapshot(self) -> Dict[str, int]:
        report_ctx = getattr(self.t, "report_ctx", None)
        if not report_ctx:
            return {"screenshots": 0, "table_snapshots": 0, "notifications": 0}
        return {
            "screenshots": self._artifact_count("screenshot"),
            "table_snapshots": len(report_ctx.tables),
            "notifications": len(report_ctx.notifications),
        }

    def _stage_evidence_diff(self, start_counts: Mapping[str, int]) -> Dict[str, int]:
        end_counts = self._stage_snapshot()
        return {key: max(0, end_counts.get(key, 0) - int(start_counts.get(key, 0))) for key in end_counts}

    def _reason_code_from_exception(self, exc: Exception, default: str) -> str:
        if isinstance(exc, UIAutomationError) and exc.code:
            return str(exc.code).upper()
        return default

    def _record_error(self, message: str, reason_code: str, stage: str) -> None:
        report_ctx = getattr(self.t, "report_ctx", None)
        if report_ctx:
            report_ctx.add_error(message, reason_code=reason_code, stage=stage)

    def _record_soft_fail(self, message: str, reason_code: str, stage: str) -> None:
        report_ctx = getattr(self.t, "report_ctx", None)
        if report_ctx:
            report_ctx.add_soft_fail(message, reason_code=reason_code, stage=stage)

    def _start_stage(self, stage: str) -> tuple[datetime, Dict[str, int]]:
        report_ctx = getattr(self.t, "report_ctx", None)
        if report_ctx:
            report_ctx.set_stage(stage)
        return self._now(), self._stage_snapshot()

    def _end_stage(
        self,
        stage: str,
        stage_records: List[Dict[str, Any]],
        started_at: datetime,
        start_counts: Mapping[str, int],
        status: str,
        summary: str,
        *,
        error: Optional[Mapping[str, str]] = None,
    ) -> None:
        report_ctx = getattr(self.t, "report_ctx", None)
        ended_at = self._now()
        record = {
            "stage": stage,
            "status": status,
            "summary": summary,
            "started_at": self._iso(started_at),
            "ended_at": self._iso(ended_at),
            "elapsed_ms": self._elapsed_ms(started_at, ended_at),
            "evidence_counts": self._stage_evidence_diff(start_counts),
            "error": dict(error or {}),
        }
        stage_records.append(record)
        if report_ctx:
            report_ctx.set_stage("")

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
                            {
                                "label": field.label,
                                "control_type": control_type.value,
                                "reason": "upload_skip",
                            },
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
                        {
                            "label": field.label,
                            "control_type": control_type.value,
                            "value": actual,
                        },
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

    def _assert_row_exists(self, criteria: Dict[str, str]) -> int:
        idx = self.t.table_utils.find_row(criteria)
        assert idx is not None, f"新增后未在表格找到行: {criteria}"
        return idx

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

    # ------------------------- 动作实现 -------------------------
    def _probe_capabilities(self) -> Dict[str, bool]:
        return {
            "query": self.t.finder.exists("查询", by="text"),
            "reset": self.t.finder.exists("重置", by="text"),
            "create": self.t.finder.exists("新增", by="text"),
            "delete_batch": self.t.finder.exists("批量删除", by="text"),
            "delete": self.t.finder.exists("删除", by="text"),
            # update/delete_row 这里不盲猜 True，避免误报：靠实际动作点击来验证
            "update": True,
            "delete_row": True,
        }

    def _run_query_action(
        self,
        spec: PageSpec,
        capabilities: Dict[str, bool],
        *,
        soft_fail: bool,
        fields: Dict[str, List[str]],
        executed: List[str],
        stage: str,
    ) -> tuple[str, str, Dict[str, Any], Dict[str, str], str]:
        report_ctx = getattr(self.t, "report_ctx", None)
        query_check: Dict[str, Any] = {
            "total": 0,
            "passed": 0,
            "failed": 0,
            "failed_fields": [],
        }
        criteria: Dict[str, str] = {}
        reason_code = ""

        if not capabilities.get("query"):
            msg = "声明有查询权限，但 UI 未探测到“查询”按钮"
            if soft_fail:
                self._record_soft_fail(msg, REASON_CODES["CAPABILITY_MISSING"], stage)
                return "SKIP", msg, query_check, criteria, REASON_CODES["CAPABILITY_MISSING"]
            self._record_error(msg, REASON_CODES["CAPABILITY_MISSING"], stage)
            return "FAIL", msg, query_check, criteria, REASON_CODES["CAPABILITY_MISSING"]

        try:
            titles = self.t.query_panel.get_query_titles()
            labels = [t.get("label", "").strip() for t in titles if t.get("label")]
            fields["query"].extend(labels)
            executed.append("query_meta")
            if report_ctx:
                report_ctx.add_step("query.meta", {"count": len(labels), "labels": labels[:10]})

            if not labels:
                msg = "查询字段为空，无法执行查询"
                self._record_soft_fail(msg, REASON_CODES["QUERY_FAILED"], stage)
                return "FAIL", msg, query_check, criteria, REASON_CODES["QUERY_FAILED"]

            records = self.t.query_panel.fill_and_assert(labels, table=self.t.table_utils, timeout_ms=30000)
            executed.append("query_assert")

            failed_fields = [r.get("field") for r in records if r.get("error") or not r.get("passed", False)]
            failed_fields = [str(f) for f in failed_fields if f]
            total = len(records)
            passed = total - len(failed_fields)
            query_check = {
                "total": total,
                "passed": max(0, passed),
                "failed": max(0, total - max(0, passed)),
                "failed_fields": failed_fields[:10],
            }
            criteria = {"labels": ", ".join(labels[:5])}

            if failed_fields:
                msg = f"查询字段校验失败: {len(failed_fields)}/{total}"
                self._record_soft_fail(msg, REASON_CODES["QUERY_FAILED"], stage)
                return "FAIL", msg, query_check, criteria, REASON_CODES["QUERY_FAILED"]

            msg = f"查询校验通过: {passed}/{total}"
            return "PASS", msg, query_check, criteria, reason_code

        except Exception as exc:
            reason_code = self._reason_code_from_exception(exc, REASON_CODES["QUERY_FAILED"])
            msg = f"查询失败: {exc}"
            self._record_error(msg, reason_code, stage)
            return "FAIL", msg, query_check, criteria, reason_code

        finally:
            try:
                if self.t.finder.exists("重置", by="text", root=self.t.query_panel.root()):
                    self.t.query_panel.reset("重置")
                    self.t.waiter.refresh_complete(timeout_ms=20000)
            except Exception:
                pass

    def _run_create_action(
        self,
        capabilities: Dict[str, bool],
        *,
        fields: Dict[str, List[str]],
        executed: List[str],
        generated_data: Dict[str, Any],
        stage: str,
    ) -> tuple[str, str, Dict[str, Any], Dict[str, str], List[Dict[str, str]], str]:
        report_ctx = getattr(self.t, "report_ctx", None)
        crud_check: Dict[str, Any] = {
            "assert_points": [],
            "created_keys": {},
            "changed_field": "",
            "expected_value": "",
        }
        criteria: Dict[str, str] = {}
        primary_keys: List[Dict[str, str]] = []
        reason_code = ""

        if not capabilities.get("create"):
            msg = "声明有新增权限，但 UI 未探测到“新增”按钮"
            self._record_soft_fail(msg, REASON_CODES["CAPABILITY_MISSING"], stage)
            return "SKIP", msg, crud_check, criteria, primary_keys, REASON_CODES["CAPABILITY_MISSING"]

        try:
            self.t.finder.button("新增").click()
            filled = self._open_dialog_and_fill()
            crud_check["assert_points"].append("dialog.fill")

            ok, msg = self.t.submit_dialog(title="新增", wait_refresh=True)
            if not ok:
                raise AssertionError(msg)
            crud_check["assert_points"].append("dialog.submit")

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
            crud_check["assert_points"].append("table.assert_row")
            crud_check["created_keys"] = criteria

            generated_data.update(filled)
            fields["form"].extend([k for k in filled.keys() if k])
            executed.append("create")

            if report_ctx:
                report_ctx.add_step(
                    "smoke.create",
                    {"result": "pass", "criteria": criteria, "row_index": row_index},
            )

            primary_keys = [{"key": k, "value": str(v)} for k, v in criteria.items()][:3]
            msg = "新增成功并在表格中定位到记录"
            return "PASS", msg, crud_check, criteria, primary_keys, reason_code

        except Exception as exc:
            reason_code = self._reason_code_from_exception(exc, REASON_CODES["CREATE_FAILED"])
            msg = f"新增失败: {exc}"
            self._record_error(msg, reason_code, stage)
            if report_ctx:
                report_ctx.add_step("smoke.create", {"result": "fail", "error": str(exc)})
            crud_check["assert_points"].append("create.failed")
            return "FAIL", msg, crud_check, criteria, primary_keys, reason_code

    # ------------------------- 主流程 -------------------------
    def run_action(self, spec: PageSpec, action_label: str, soft_fail: bool = True) -> SmokeActionResult:
        report_ctx = getattr(self.t, "report_ctx", None)
        page_name = " > ".join(spec.menu_path)
        action = self._normalize_action(action_label)

        if report_ctx and not report_ctx.action:
            report_ctx.set_action(action_label)
        if report_ctx:
            report_ctx.set_paths(spec.menu_path, spec.query_path)

        executed: List[str] = []
        generated_data: Dict[str, Any] = {}
        fields: Dict[str, List[str]] = {"form": [], "table": [], "query": []}
        capabilities: Dict[str, bool] = {}
        stage_records: List[Dict[str, Any]] = []
        query_check: Dict[str, Any] = {"total": 0, "passed": 0, "failed": 0, "failed_fields": []}
        crud_check: Dict[str, Any] = {"assert_points": [], "created_keys": {}, "changed_field": "", "expected_value": ""}
        criteria: Dict[str, str] = {}
        primary_keys: List[Dict[str, str]] = []
        action_stage = f"action.{action.lower() or 'unknown'}"

        # 1) 导航
        nav_stage = "navigate"
        nav_start, nav_counts = self._start_stage(nav_stage)
        try:
            ok = self.t.navigate_to(spec.menu_path, query_path=spec.query_path)
            if not ok:
                msg = "导航失败"
                self._record_error(msg, REASON_CODES["NAVIGATION_FAILED"], nav_stage)
                self._end_stage(nav_stage, stage_records, nav_start, nav_counts, "FAIL", msg, error={"reason_code": REASON_CODES["NAVIGATION_FAILED"], "message": msg})
                return self._build_result(
                    spec,
                    action_label,
                    action,
                    capabilities,
                    generated_data,
                    fields,
                    executed,
                    query_check,
                    crud_check,
                    stage_records,
                    criteria,
                    primary_keys,
                )
            self._ensure_page_ready()
            if report_ctx:
                report_ctx.set_page_url(self.t.page.url)
            msg = "导航完成"
            self._end_stage(nav_stage, stage_records, nav_start, nav_counts, "PASS", msg)
        except Exception as exc:
            reason_code = self._reason_code_from_exception(exc, REASON_CODES["NAVIGATION_EXCEPTION"])
            msg = f"导航异常: {exc}"
            self._record_error(msg, reason_code, nav_stage)
            self._end_stage(nav_stage, stage_records, nav_start, nav_counts, "FAIL", msg, error={"reason_code": reason_code, "message": str(exc)})
            return self._build_result(
                spec,
                action_label,
                action,
                capabilities,
                generated_data,
                fields,
                executed,
                query_check,
                crud_check,
                stage_records,
                criteria,
                primary_keys,
            )

        # 2) 页面后端错误检查
        backend_stage = "backend_check"
        backend_start, backend_counts = self._start_stage(backend_stage)
        backend_error = self._page_backend_error()
        if backend_error:
            msg = f"页面后端错误提示: {backend_error}"
            self._record_error(msg, REASON_CODES["PAGE_BACKEND_ERROR"], backend_stage)
            self._end_stage(backend_stage, stage_records, backend_start, backend_counts, "FAIL", msg, error={"reason_code": REASON_CODES["PAGE_BACKEND_ERROR"], "message": backend_error})
            return self._build_result(
                spec,
                action_label,
                action,
                capabilities,
                generated_data,
                fields,
                executed,
                query_check,
                crud_check,
                stage_records,
                criteria,
                primary_keys,
            )
        self._end_stage(backend_stage, stage_records, backend_start, backend_counts, "PASS", "未检测到后端错误")

        # 3) 能力探测
        cap_stage = "capabilities"
        cap_start, cap_counts = self._start_stage(cap_stage)
        try:
            capabilities = self._probe_capabilities()
            summary = f"能力探测完成: {sum(1 for v in capabilities.values() if v)}"
            self._end_stage(cap_stage, stage_records, cap_start, cap_counts, "PASS", summary)
        except Exception as exc:
            reason_code = self._reason_code_from_exception(exc, REASON_CODES["CAPABILITY_PROBE_FAILED"])
            msg = f"能力探测失败: {exc}"
            self._record_error(msg, reason_code, cap_stage)
            self._end_stage(cap_stage, stage_records, cap_start, cap_counts, "FAIL", msg, error={"reason_code": reason_code, "message": str(exc)})
            return self._build_result(
                spec,
                action_label,
                action,
                capabilities,
                generated_data,
                fields,
                executed,
                query_check,
                crud_check,
                stage_records,
                criteria,
                primary_keys,
            )

        # 4) 动作执行
        act_start, act_counts = self._start_stage(action_stage)
        status = "SKIP"
        summary = "未执行动作"
        stage_error: Dict[str, str] = {}
        if action == "QUERY":
            status, summary, query_check, criteria, reason_code = self._run_query_action(
                spec,
                capabilities,
                soft_fail=soft_fail,
                fields=fields,
                executed=executed,
                stage=action_stage,
            )
            if status != "PASS":
                stage_error = {"reason_code": reason_code or REASON_CODES["QUERY_FAILED"], "message": summary}
        elif action == "CREATE":
            status, summary, crud_check, criteria, primary_keys, reason_code = self._run_create_action(
                capabilities,
                fields=fields,
                executed=executed,
                generated_data=generated_data,
                stage=action_stage,
            )
            if status != "PASS":
                stage_error = {"reason_code": reason_code or REASON_CODES["CREATE_FAILED"], "message": summary}
        else:
            msg = f"动作未实现: {action_label}"
            self._record_soft_fail(msg, REASON_CODES["ACTION_NOT_IMPLEMENTED"], action_stage)
            status = "SKIP"
            summary = msg
            stage_error = {"reason_code": REASON_CODES["ACTION_NOT_IMPLEMENTED"], "message": msg}

        self._end_stage(action_stage, stage_records, act_start, act_counts, status, summary, error=stage_error)

        # 5) 尝试抽取表头字段（用于 Fields & Mapping）
        table_stage = "table_fields"
        table_start, table_counts = self._start_stage(table_stage)
        try:
            table = self.t.page.locator(".vxe-table, .el-table, table").first
            if table.count() > 0 and table.is_visible():
                columns = self.t.table_utils.get_headers()
                fields["table"].extend([col.name for col in columns])
                summary = f"抽取表头成功: {len(columns)}"
                self._end_stage(table_stage, stage_records, table_start, table_counts, "PASS", summary)
            else:
                summary = "未检测到表格"
                self._end_stage(table_stage, stage_records, table_start, table_counts, "SKIP", summary)
        except Exception as exc:
            msg = f"抽取表头失败: {exc}"
            reason_code = self._reason_code_from_exception(exc, REASON_CODES["CREATE_ASSERT_FAILED"])
            self._record_soft_fail(msg, reason_code, table_stage)
            self._end_stage(table_stage, stage_records, table_start, table_counts, "FAIL", msg, error={"reason_code": reason_code, "message": str(exc)})

        return self._build_result(
            spec,
            action_label,
            action,
            capabilities,
            generated_data,
            fields,
            executed,
            query_check,
            crud_check,
            stage_records,
            criteria,
            primary_keys,
        )

    def _build_result(
        self,
        spec: PageSpec,
        action_label: str,
        action: str,
        capabilities: Dict[str, bool],
        generated_data: Dict[str, Any],
        fields: Dict[str, List[str]],
        executed: List[str],
        query_check: Dict[str, Any],
        crud_check: Dict[str, Any],
        stage_records: List[Dict[str, Any]],
        criteria: Dict[str, str],
        primary_keys: List[Dict[str, str]],
    ) -> SmokeActionResult:
        report_ctx = getattr(self.t, "report_ctx", None)
        errors = list(report_ctx.errors) if report_ctx else []
        soft_fails = list(report_ctx.soft_fails) if report_ctx else []

        final_status = "PASSED"
        if errors:
            final_status = "FAILED"
        elif soft_fails:
            final_status = "SOFT_FAIL"

        if errors:
            message = str(errors[-1].get("message", "测试失败"))
        elif soft_fails:
            message = str(soft_fails[-1].get("message", "存在 soft-fail"))
        else:
            message = "执行完成"

        # 尽量保留关键复现键
        if not primary_keys and report_ctx:
            primary_keys = report_ctx.result_summary.get("repro", {}).get("primary_keys", []) or []

        return SmokeActionResult(
            page=" > ".join(spec.menu_path),
            menu_path=list(spec.menu_path),
            query_path=spec.query_path,
            declared_actions=list(spec.actions),
            display_name=" > ".join(spec.menu_path),
            action_label=action_label,
            action=action,
            capabilities=capabilities,
            generated_data=generated_data,
            fields=fields,
            executed=executed,
            query_check=query_check,
            crud_check=crud_check,
            final_status=final_status,
            message=message,
            criteria=criteria,
            primary_keys=primary_keys[:3],
            stage_records=stage_records,
        )
