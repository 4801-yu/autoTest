# 分批落地执行计划（Batch 1 ~ Batch 6）

> 目标：以“收敛冗余、强化边界、统一契约”为主线，逐批落地治理。每批只定义目标、范围、任务、验收与回滚。

## Batch 1 — 明确 SSOT 与非 SSOT 入口
- **目标**：冻结新增入口，明确 Wait/Table/Form/Actions/Reports 的唯一真源。
- **改动范围**：文档与配置说明（不改 .py）。
- **任务清单**：
  - 标注 SSOT 与非 SSOT 模块清单。
  - 产出契约 v2 草案（Table/Wait/Form/Result）。
- **验收标准**：
  - 文档中列出的 SSOT 与非 SSOT 清晰可追踪。
- **回滚策略**：
  - `git revert` 回退文档提交。

## Batch 2 — Wait 统一入口与禁止项落地
- **目标**：消除 tests/flows 中直接 sleep/timeout 的分散等待。
- **改动范围**：`tests/`、`flows/` 中等待调用点（允许改 .py）。
- **任务清单**：
  - 替换 `page.wait_for_timeout()`/`time.sleep()` 为 `Waiter`。
  - 统一超时来源优先级：显式传参 > `test_config` > `element_config`。
- **验收标准**：
  - `rg -n "wait_for_timeout|time.sleep" tests flows` 无新增结果。
  - 关键流程（CRUD/Smoke/Query）可跑通。
- **回滚策略**：
  - 单批回退：`git revert <batch_commit>`。

## Batch 3 — Table Contract 收敛
- **目标**：统一表格读取入口为 `TableUtils.get_table_data()`。
- **改动范围**：`utils/ui/table_utils.py` 与其调用点；禁止新增 `TableView`。
- **任务清单**：
  - 将流程/用例中所有表格读取集中到 TableUtils。
  - 统一 `read_rows` 返回结构，修正调用方依赖。
- **验收标准**：
  - `TableUtils.find_row_by_data()` 在 CRUD/Smoke/Query 流程中一致返回。
- **回滚策略**：
  - 回退到上批并保留 TableView 作为备用但不使用。

## Batch 4 — Form Contract 收敛
- **目标**：统一表单填充入口为 `FormHandler`。
- **改动范围**：`utils/ui/form_handler.py`、`utils/ui/form_utils.py` 与 flows/tests 调用点。
- **任务清单**：
  - flows 中所有表单填充统一 `FormHandler.fill_form/ fill_form_smart`。
  - 将 `form_controls/*` 明确为 FUTURE，不进入主流程。
- **验收标准**：
  - 表单类用例通过率与失败信息一致（errors/soft_fails 明确）。
- **回滚策略**：
  - 若出现回归，回退到 Batch 3 并保留 FormUtils 兼容调用点。

## Batch 5 — Actions/Finders 入口收敛
- **目标**：按钮与输入动作统一到 `ElementActions`，减少 `_find_button` 等重复逻辑。
- **改动范围**：`tests/test_base.py`、`flows/*`、`tests/examples/*`。
- **任务清单**：
  - 将 `_find_button` 调用逐步替换为 `ElementActions.click_button` 或 `ElementFinder.find_button`。
  - flows 中点击操作仅调用 Actions/SSOT。
- **验收标准**：
  - `_find_button` 在 flows/tests 中调用显著减少或清零。
  - CRUD/Smoke 用例通过率不下降。
- **回滚策略**：
  - 保留 `_find_button` 作为兼容入口，并回退到 Batch 4。

## Batch 6 — Result Contract & Report 收敛
- **目标**：所有流程输出统一对接 `ReportContext` 字段结构。
- **改动范围**：`tests/conftest.py`、`utils/reports/report_context.py`、`flows/*`。
- **任务清单**：
  - 统一 errors/soft_fails/debug/per_step 字段落盘。
  - pytest-html 仅消费 ReportContext 字段。
- **验收标准**：
  - 每个用例生成 `context.json`，包含统一结构字段。
  - pytest-html 报告字段稳定、无缺失。
- **回滚策略**：
  - 回退到 Batch 5 并保留旧报告结构兼容。
