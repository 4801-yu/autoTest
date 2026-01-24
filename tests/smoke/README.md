# Smoke 重构架构说明（事件驱动 + Pipeline）

本目录为全新架构（不考虑向后兼容）。核心目标：

- **报告逻辑与业务流程解耦**：stage 只做业务与事件上报，不直接写 `report_ctx`。
- **测试声明式**：用例只声明 `spec / action / soft_fail`，不写过程式报告代码（仅允许一次 `set_display_name`）。
- **事件驱动**：所有报告数据通过事件总线自动收集。
- **可组合**：通过 stage pipeline 组合流程。
- **可测试**：stage 为纯逻辑单元，可注入 fake `base_test / event_bus` 做单测。
- **错误处理统一**：`stage.execute()` 负责捕获并上报事件，orchestrator 收敛为统一 result。
- **报告输出统一**：
  - 自定义 HTML 详情块（可嵌入 pytest-html）
  - JSON 结果文件
  - artifacts 列表

---

## 1. 总体数据流

```text
Test(spec, action)
  -> EventBus
  -> SmokeOrchestrator
      -> StageBuilder
      -> [Stage.execute ...]
          -> emit(Event)
  -> AutoReporter / EvidenceCollector (listeners)
      -> ReportContext
  -> ResultBuilder
      -> result.json
```

关键点：

1. **Stage 只 emit event**，不碰 `report_ctx`。
2. `AutoReporter` 监听事件并写入 `ReportContext`。
3. `EvidenceCollector` 在关键节点自动截图，并通过 `ARTIFACT_CREATED` 事件回流到报告系统。
4. `SmokeOrchestrator` 统一收敛失败为结构化 result。

---

## 2. 目录结构

- `events/`：事件类型与事件总线
- `contexts/`：运行态上下文与结果构建
- `stages/`：可组合的业务 stage
- `orchestrators/`：pipeline 构建与执行
- `reporting/`：自动报告与证据收集

---

## 3. 结果结构（稳定 schema）

`ResultBuilder` 产出统一结构：

```json
{
  "action": "QUERY|CREATE|UPDATE|DELETE|...",
  "final_status": "PASSED|FAILED|SOFT_FAIL",
  "message": "...",
  "spec": {
    "menu_path": ["..."],
    "query_path": "...",
    "full_menu": "...",
    "actions": ["..."]
  },
  "capabilities": {},
  "stage_results": {},
  "generated_data": {},
  "criteria": {},
  "primary_keys": [{"key": "...", "value": "..."}],
  "metrics": {"duration_ms": 0, "stages": []},
  "artifacts": [{"path": "...", "kind": "...", "label": "..."}],
  "errors": [],
  "warnings": []
}
```

---

## 4. Stage 约束（强制）

- ✅ 允许：
  - 调用 `base_test` 注入对象（`Waiter / FormUtils / DialogUtils / QueryPanel / TableUtils / CapabilityProbe / Notification / ReportContext`）
  - emit 事件
- ❌ 禁止：
  - 直接调用 `report_ctx`
  - 在 stage 内 `pytest.fail`

---

## 5. 如何扩展新能力（示例：ExportStage）

1. 在 `stages/` 新增 `export_stage.py`
2. 在 `StageBuilder.ACTION_PIPELINES` 注册：
   - `"EXPORT": (ExportStage,)`
3. 其他层不需要改动

这保证了新增 stage 的扩展成本最低。
