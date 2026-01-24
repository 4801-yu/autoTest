# Smoke 测试新架构（彻底重构版）

目标：
- **报告逻辑与业务流程完全解耦**（Stage 只 emit event，不碰 `report_ctx`）。
- **声明式用例**：用例只声明意图（`spec / action / soft_fail`）。
- **事件驱动**：所有报告数据通过事件自动收集。
- **可组合 pipeline**：通过小型 stage 组合形成流程。
- **可测试**：每个 stage 都是纯逻辑，可注入 fake `base_test / event_bus`。
- **统一错误处理**：`stage.execute` 负责捕获并上报事件，orchestrator 收敛为统一结果结构。
- **多输出**：HTML details（可嵌入 pytest-html）+ JSON 结果文件 + artifacts 列表。

## 总体分层

```text
Test (声明式)
  -> SmokeOrchestrator
      -> Stage pipeline (navigation/capability/query/...)
          -> EventBus.emit(Event)
              -> AutoReporter / EvidenceCollector
                  -> ReportContext
```

## 关键约束

- Stage 内 **禁止直接调用 `report_ctx`**。
- 失败截图仍由 `tests/conftest.py::pytest_runtest_makereport` 统一负责。
- `BaseTest` 不允许 new 工具类；所有依赖必须 fixture 注入。

## 目录说明

- `events/`：事件类型与事件总线。
- `contexts/`：运行态上下文与最终结果结构。
- `stages/`：小而稳的原子 stage。
- `orchestrators/`：pipeline 构建与执行编排。
- `reporting/`：自动报告与证据收集（事件监听者）。
- `test_smoke_crud.py`：声明式用例入口。

## 统一结果结构（ResultBuilder）

最终结果 schema：

```json
{
  "action": "QUERY|CREATE|UPDATE|DELETE|...",
  "final_status": "PASSED|FAILED|SOFT_FAIL",
  "message": "...",
  "spec": {"menu_path": [], "query_path": "", "full_menu": "", "actions": []},
  "capabilities": {},
  "stage_results": {},
  "generated_data": {},
  "criteria": {},
  "primary_keys": [{"key": "", "value": ""}],
  "metrics": {"duration_ms": 0, "stages": []},
  "artifacts": [{"path": "", "kind": "", "label": ""}],
  "errors": [],
  "warnings": []
}
```

## 如何扩展新能力（例如 ExportStage）

1. 在 `stages/` 下新增 `export_stage.py`，实现 `BaseStage`。
2. 在 `orchestrators/stage_builder.py` 注册：
   - `build_stage_registry` 增加实例
   - `build_pipeline("EXPORT")` 增加 stage 名称

无需改动报告层：只要 emit event，就能被自动收集。
