# SSOT Policy（唯一真源与弃用策略）

> 目标：收敛冗余、强化边界、统一契约。在不改动当前代码的前提下，明确“唯一真源（SSOT）”与“非 SSOT 模块”的治理状态。

## 1) 能力唯一真源（SSOT）

### Wait（等待）
- **SSOT 文件**：`utils/ui/waiter.py`
- **核心入口**：
  - `Waiter.wait_for_page_loading(timeout)`
  - `Waiter.wait_for_table_loading(timeout)`
  - `Waiter.wait_for_dialog(timeout)`
- **契约摘要**：
  - 负责页面/表格/弹窗统一等待，测试与流程层应只调用此入口。
  - 超时来源优先使用 `config/test_config.py` 或调用方显式传参。

### Table（表格）
- **SSOT 文件**：`utils/ui/table_utils.py`
- **核心入口**：
  - `TableUtils.get_table_data(table_selector=None)` 视为 **read_rows**
  - `TableUtils.get_column_meta(table)` 视为列定义来源
- **read_rows 契约**：返回 `List[Dict[col_name, cell_text]]`，列名来自 `get_column_meta()`。

### Form（表单）
- **SSOT 文件**：`utils/ui/form_handler.py`
- **核心入口**：
  - `FormHandler.fill_form(form_data, container=None)`
  - `FormHandler.fill_form_smart(container=None)`
- **字段填充契约（最小行为）**：
  - Input：可填充 `input/textarea`，返回实际写入值。
  - Select：支持 `.el-select` 下拉选择，返回选中值。
  - DateRange：支持 `.el-date-editor`/range input，返回日期字符串。
  - 具体填充策略由 `FormUtils.fill_field()` 与 `FormUtils._fill_*` 兜底提供。

### Actions（元素动作）
- **SSOT 文件**：`utils/element/element_actions.py`
- **核心入口**：
  - `ElementActions.click/fill/type/press_key/select_option/...`
  - `ElementActions.click_button(text, exact=True)`
- **范围**：所有点击、输入、表单操作的对外入口统一在 Actions 层。

### Reports（结果与 artifacts）
- **SSOT 文件**：`utils/reports/report_context.py`
- **核心入口**：
  - `get_report_context(item)`
  - `ReportContext.write_context()`
- **唯一写入口**：结果写入与 artifacts 归档应通过 `ReportContext` 聚合；pytest-html 由 `tests/conftest.py` 读取并展示。

---

## 2) 非 SSOT 模块治理状态与调用点

> 标记说明：
> - **DEPRECATED**：禁止新增引用，仅保留兼容。
> - **FUTURE**：骨架/未接入，不得用于主流程。
> - **INTERNAL**：仅供 SSOT 内部调用，不作为对外入口。

### 2.1 DEPRECATED
1. **`tests/test_base.py::_find_button`（按钮查找）**
   - 状态：**DEPRECATED**（与 `ElementActions.click_button`/`ElementFinder.find_button` 重叠）
   - 现有调用点：
     - `flows/create_flow.py` / `flows/update_flow.py` / `flows/delete_flow.py` / `flows/query_flow.py`
     - `flows/query_config_flow.py` / `flows/smoke_flow.py`
     - `tests/examples/test_create.py` / `tests/examples/test_delete.py` / `tests/examples/test_read.py`

### 2.2 FUTURE
1. **`utils/element/wait_strategies.py`（WaitManager 等待策略库）**
   - 状态：**FUTURE**（实现存在，但主流程未接入）
   - 现有调用点：无（仅文件内自调用示例）。
2. **`utils/ui/table.py::TableView`（表格视图骨架）**
   - 状态：**FUTURE**（未接入主流程）
   - 现有调用点：无。
3. **`utils/ui/form_controls/*`（控件适配骨架）**
   - 状态：**FUTURE**（占位实现，不应进入主流程）
   - 现有调用点：无。
4. **`pages/*`（页面对象骨架）**
   - 状态：**FUTURE**（与 tests/pages 并存，未接入主流程）
   - 现有调用点：无。

### 2.3 INTERNAL
1. **`utils/ui/form_utils.py`（表单底层实现）**
   - 状态：**INTERNAL**（仅被 FormHandler/DialogUtils/ElementActions 使用）
   - 现有调用点：
     - `utils/ui/form_handler.py`
     - `utils/ui/dialog_utils.py`
     - `utils/element/element_actions.py`
2. **`utils/ui/query_panel.py`（查询面板适配）**
   - 状态：**INTERNAL**（仅 QueryFlow/QueryChecker 使用）
   - 现有调用点：
     - `flows/query_flow.py`
     - `utils/ui/query_check.py`
3. **`utils/ui/query_check.py`（查询校验器）**
   - 状态：**INTERNAL**（仅 SmokeFlow 使用）
   - 现有调用点：
     - `flows/smoke_flow.py`
4. **`utils/element/element_finder.py`（定位器实现）**
   - 状态：**INTERNAL**（被 Actions/UI Utils/Pages 使用，不应由 tests/flows 直接新增调用）
   - 现有调用点：
     - `tests/conftest.py`, `tests/pages/*`, `utils/ui/*`, `utils/element/element_actions.py`

---

## 3) SSOT 使用原则（治理口径）
- tests/flows 仅调用 SSOT 入口（Waiter/TableUtils/FormHandler/ElementActions/ReportContext）。
- 所有新增能力必须归属某一 SSOT 文件，否则视为“冗余能力”。
- 非 SSOT 模块不得新增调用点，仅允许兼容或内部调用。
