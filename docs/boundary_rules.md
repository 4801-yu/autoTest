# 边界与禁止事项（治理规则）

> 目标：在不改变现有实现的前提下，明确责任边界与禁止事项，为后续治理落地提供准绳。

## 1) tests 层（必须/禁止）
- **必须**：只通过 `tests/test_base.py` 与 SSOT 工具（Waiter/TableUtils/FormHandler/ElementActions/ReportContext）调用能力。
- **禁止**：
  - 直接写 DOM selector 或 XPath。
  - 自行解析表格（不得重复 `TableUtils.get_table_data()` 逻辑）。
  - 自定义等待（不得使用 `time.sleep()`/`page.wait_for_timeout()`）。
  - 直接操作 `playwright.sync_api` 的 Page/Locator（除 fixture 注入外）。

## 2) flows 层（必须/禁止）
- **必须**：只做业务流程编排，复用 BaseTest 与 SSOT 工具。
- **禁止**：
  - 写 DOM 细节或控件识别逻辑（例如 selector/XPath）。
  - 自行实现表格/表单解析。
  - 直接处理 pytest hooks 或报告落盘逻辑。

## 3) utils 层（必须/禁止）
- **必须**：只提供能力型工具，保持可复用与可测试。
- **禁止**：
  - 依赖 `tests/` 或 `flows/`（避免向上耦合）。
  - 在工具层中写业务断言。

## 4) BaseTest 责任边界
- **必须**：
  - 提供流程辅助（导航、登录、提交、等待封装）。
  - 统一暴露 UI 工具的实例（`_table_utils/_form_handler/_dialog_utils`）。
- **禁止**：
  - 变成“影子工具层”（重复 ElementFinder/Actions/Form/Table 能力）。
  - 新增与业务流强绑定的流程逻辑（应放入 flows 层）。

## 5) Reports 边界
- **必须**：
  - 由 `ReportContext` 作为唯一写入口。
- **禁止**：
  - 流程/用例直接写 HTML 或拼接报告结构字段。
