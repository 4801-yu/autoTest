# 统一契约 v2（Table / Wait / Form / Result）

> 目标：建立可验证的统一契约，收敛调用口径并减少 flaky 风险。

## 1) Table Contract（read_rows 口径）

**唯一入口**：`utils/ui/table_utils.py::TableUtils.get_table_data()`

**read_rows 定义**：
- **函数名**：`TableUtils.get_table_data(table_selector=None)`
- **返回结构**：`List[Dict[col_name, cell_text]]`
- **列名来源**：
  - 通过 `TableUtils.get_column_meta(table)` 获取表头 `headers`。
  - 对 VXE：`th[colid]` / 对非 VXE：`thead th` / fallback 为 `th`。
- **空表处理**：
  - 未找到表格返回 `[]`。
  - 行为空或文本全空行会被过滤。
- **异常处理**：
  - 捕获异常后返回 `[]`，并写入日志（由 TableUtils 内部实现）。

**可验证项**：
- 返回对象应可被 `TableUtils.find_row_by_data()` 直接使用。
- `TableUtils.get_column_meta()` 的 `headers` 与 `get_table_data()` 的 keys 一致。

---

## 2) Wait Contract（等待口径）

**唯一入口**：`utils/ui/waiter.py::Waiter`

**允许的等待原语**：
- `Waiter.wait_for_page_loading(timeout)`
- `Waiter.wait_for_table_loading(timeout)`
- `Waiter.wait_for_dialog(timeout)`

**禁止项**：
- 主流程内禁止使用 `time.sleep()` 作为稳定性策略（仅允许 Waiter 统一等待）。
- tests/flows 层禁止直接使用 `page.wait_for_timeout()`。

**超时/重试来源与优先级**：
1. 显式传参（调用点提供 timeout）。
2. `config/test_config.py` 的 `TEST_CONFIG/ASSERT` 等配置默认值。
3. `config/element_config.py` 的 `TIMEOUTS` 作为底层兜底。

**可验证项**：
- 等待必须在 UI 交互后触发：导航、提交、查询、表格刷新。

---

## 3) Form Contract（表单填充口径）

**唯一入口**：`utils/ui/form_handler.py::FormHandler`

**最小交互行为**：
- **Input**：定位 `input/textarea`，执行 `fill`，返回实际写入值。
- **Select**：定位 `.el-select` 下拉，点击后选择可见 option，返回选中文本。
- **Date/DateRange**：定位 `.el-date-editor`，写入日期字符串；范围控件保证起止均可写。

**失败分级**：
- **soft_fail**：
  - 目标字段不可识别/控件类型无法判定（记录软失败，但流程可继续）。
- **error**：
  - 表单提交后出现明确错误提示（由 `BaseTest._check_error_notification()` 或 NotificationAsserts 捕获）。

**可验证项**：
- `FormHandler.fill_form()` 的返回值必须与输入字段名一致且可追溯。
- `FormHandler.fill_form_smart()` 至少填充 1 个字段，否则应视为失败并记录。

---

## 4) Result Contract（结构化结果与报告口径）

**唯一写入口**：`utils/reports/report_context.py::ReportContext.write_context()`

**结果结构规范**（建议统一字段）：
- `errors: List[str]`：硬失败原因列表
- `soft_fails: List[str]`：软失败原因列表
- `debug: Dict[str, Any]`：调试信息（选择器/截图路径/请求信息）
- `per_step: List[Dict]`：按步骤记录（step_name/status/message/timestamp）
- `artifacts: List[str]`：工件相对路径（归档到 work_id 下）

**pytest-html 消费口径**：
- 仅从 `ReportContext.to_user_properties()` 与 `to_html_details()` 读取字段，不直接读取测试对象内部状态。

**可验证项**：
- 每个测试用例都应生成 `context.json`（含 work_id/test_id/nodeid）。
- `artifacts` 为相对 `output/results` 的路径。
