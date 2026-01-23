# Report Schema v1

本文件为 UI 自动化 CRUD 冒烟测试的 Report Schema v1 契约，包含协议定义与固定渲染规范。

## 1. 顶层协议：ReportContext Schema

### 1.1 版本与兼容

- `schema_version: str`，必填，格式："1.x"
- 渲染器必须按版本分支处理：1.x 可向后兼容新增字段；删除/重命名必须升主版本。
- `run_id: str`，必填。一次 pytest 运行的唯一标识（建议：YYYYMMDD_HHMMSS 或 CI build id）。
- `work_id: str`，必填。用例唯一标识（建议 = pytest nodeid 或其 hash；同时用于 artifacts 目录名）。
- `test_id: str`，必填。pytest nodeid 的安全化版本（用于路径/文件名）。
- `nodeid: str`，必填。pytest nodeid 原文（用于定位用例源）。
- `display_name: str`，可选。报告上显示的友好名称（例如：基础数据 > 物料列表）。

### 1.2 页面与导航信息

- `page: PageMeta`，必填
- `menu_path: List[str]`，必填（允许空列表，但不建议）
- `query_path: str`，可选（URL path，如 /basic-data/material-list）
- `url: str`，可选（最终到达页面 URL）
- `module: str`，可选（业务模块归类）
- `tenant: str`，可选（多租户系统可用）

### 1.3 环境信息

- `env: EnvMeta`，必填
- `base_url: str`，必填
- `browser: str`，必填（chromium|firefox|webkit 或更详细）
- `headless: bool`，必填
- `viewport: {"width": int, "height": int}`，必填
- `locale/timezone: str`，可选
- `username: str`，可选（不建议存明文敏感信息；可存别名或账号标识）

### 1.4 执行动作与结果（核心）

- `actions: ActionMeta`，必填
  - `declared: List[Action]`，必填（SmokeFlow 声明要做什么）
  - `executed: List[Action]`，必填（实际执行成功进入执行链的动作）
  - `skipped: List[ActionSkip]`，可选（为什么跳过：能力不足/无数据/前置失败）
- `result: ResultSummary`，必填（“最终总结”）
  - `status: Status`，必填（PASSED|FAILED|SOFT_FAIL|SKIPPED）
  - `stage: Stage`，必填（失败/结束所在阶段）
  - `reason_code: ReasonCode`，必填（归一化错误码）
  - `message: str`，必填（给人看的 1 句话）
  - `started_at: str`，必填（ISO 8601）
  - `ended_at: str`，必填（ISO 8601）
  - `duration_ms: int`，必填
  - `metrics: Metrics`，必填（见下）
  - `checks: ChecksSummary`，可选（CRUD/Query 等关键断言摘要）
  - `repro: ReproInfo`，可选（复现信息：url、关键筛选、主键等）

#### Action / Stage / Status / ReasonCode（枚举）

- Action（动作枚举）：
  - NAVIGATE | QUERY | CREATE | UPDATE | DELETE | IMPORT | EXPORT | VERIFY | CLEANUP
- Stage（阶段枚举）：
  - SETUP | NAVIGATE | QUERY | CREATE | UPDATE | DELETE | IMPORT | EXPORT | VERIFY | CLEANUP | TEARDOWN
- Status：
  - PASSED | FAILED | SOFT_FAIL | SKIPPED
- ReasonCode（至少覆盖这些）：
  - WAIT_TIMEOUT | NAVIGATE_FAIL | DIALOG_NOT_FOUND | ELEMENT_NOT_FOUND | TABLE_ASSERT_FAIL | COLUMN_MISALIGN
  - FIELD_MAPPING_FAIL | QUERY_ASSERT_FAIL | NETWORK_ERROR | UNEXPECTED_EXCEPTION | PERMISSION_DENIED
  - DATA_PRECONDITION_FAIL
- 规则：`result.stage` 和 `result.reason_code` 必须永远给值。即使异常未知，也用 `UNEXPECTED_EXCEPTION`。

### 1.5 结构化步骤（Steps）

- `steps: List[Step]`，必填（可以为空，但建议至少记录关键节点）
- `ts: str` ISO 8601，必填
- `stage: Stage`，必填
- `name: str`，必填（机器可检索的短名，如 wait.dialog.visible）
- `title: str`，必填（人可读短句，如 等待弹窗出现）
- `target: str`，可选（selector/locator/URL/列名）
- `data: dict`，可选（结构化字段，禁止塞超大列表）
- `outcome: Outcome`，必填（PASS|FAIL|SKIP|INFO）
- `duration_ms: int`，可选
- `error: ErrorItem`，可选（失败时必填）

### 1.6 错误与软失败（统一结构）

- `errors: List[ErrorItem]`，必填（失败时通常非空）
- `soft_fails: List[ErrorItem]`，必填（soft_fail 策略）

ErrorItem：

- `code: ReasonCode`，必填
- `message: str`，必填
- `stage: Stage`，必填
- `step: str`，可选（step.name）
- `context: dict`，可选（url/selector/expected/actual 等）
- `stack: str`，可选（截断后的栈）
- `ts: str`，必填

规则：errors/soft_fails 内不得出现“纯字符串”；必须是结构化 ErrorItem。

### 1.7 字段与映射诊断（Fields & Mapping）

- `fields: FieldsMeta`，必填
  - `form: List[str]`
  - `query: List[str]`
  - `table: List[str]`
  - `mapping: MappingDiagnostics`，可选

MappingDiagnostics（建议结构）：

- `missing_in_table: List[str]`（查询字段不在表格列）
- `similar_candidates: Dict[str, List[str]]`（field -> top candidates）
- `strategy: str`（例如 key_first_then_name_fallback）
- `notes: List[str]`

### 1.8 表格与快照（Tables）

- `tables: List[TableSnapshot]`，可选（有则写）
- `TableSnapshot`：
  - `ts: str`
  - `stage: Stage`
  - `table_id: str`（页面内多表格区分）
  - `columns: List[str]`（按渲染顺序）
  - `rows_preview: List[Dict[str, str]]`（最多 N 行）
  - `row_count: int`，可选
  - `diagnostics: dict`，可选（列对齐/错位检测结果）

### 1.9 弹窗与通知（Dialogs/Notifications）

- `dialogs: List[DialogInfo]`，可选
  - `title: str`
  - `visible: bool`
  - `fields: List[str]`，可选
  - `ts: str`
- `notifications: List[NotificationInfo]`，可选
  - `type: success|warning|error|info`
  - `message: str`
  - `ts: str`

### 1.10 Artifacts（统一结构）

- `artifacts: List[Artifact]`，必填（可为空）
- `Artifact`：
  - `kind: screenshot|html|json|log|video|trace|file`
  - `name: str`（简短名，如 on_failure / after_create）
  - `path: str`（相对 results 目录）
  - `ts: str`
  - `mime: str`，可选
  - `meta: dict`，可选（例如：stage、selector、url）

规则：Artifacts 不允许只存字符串路径；必须是结构化对象，确保渲染一致。

### 1.11 Metrics（统一统计）

- `metrics: Metrics`（挂在 result.metrics 中）
  - `fields_count: {form:int, query:int, table:int}`
  - `errors_count: int`
  - `soft_fails_count: int`
  - `artifacts_count: int`
  - `query_check: {total:int, passed:int, failed:int}`（如果做了）
  - `crud: {create:Status?, update:Status?, delete:Status? ...}`（若执行）

## 2. 渲染规范：Render Spec

### 2.1 详情区固定 6 块（顺序与默认展开策略）

1. Overview（默认展开）
2. Result Summary（默认展开）
3. Evidence（默认展开，失败必展开；通过可折叠）
4. Fields & Mapping（默认折叠；失败时展开）
5. Steps Timeline（默认折叠；失败时展开）
6. Raw Attachments（默认折叠）

任何新增信息只能落入上述块中，禁止新增折叠块名称。

### 2.2 各块渲染规则

#### Overview
- 展示字段（固定顺序）：result.status、display_name/menu_path、query_path+url、actions、env、duration_ms、metrics 汇总
- 截断：menu_path 超 6 段显示前 2 + ... + 后 2；url 超 120 字符中间省略

#### Result Summary
- CRUD 矩阵（执行过的动作才显示）
- result.stage / reason_code / message
- Query check 摘要（若有）：total/passed/failed + 失败字段（最多 10）
- Repro 信息（若有）：query_path、关键筛选、主键
- 任何失败必须可定位到 stage + reason_code + last_step

#### Evidence
- 截图优先（按 ts 升序，最多 6 张）
- 失败必须至少有 on_failure 或等价截图
- 关键日志：最后 30 条 step（最多 200 行）
- WAIT_TIMEOUT 必须展示 wait target + url + timeout

#### Fields & Mapping
- Query Fields / Form Fields / Table Columns / Mapping Diagnostics（固定顺序）
- mapping missing 字段需高亮
- similar_candidates 仅展示 top3

#### Steps Timeline
- 按 Stage 分组（固定顺序）
- 组内按 ts 升序
- 每行显示 time / name / title / target / outcome / duration
- FAIL 展示 error.code + error.message + context 关键字段
- step.data 轻量化（列表 <=20，字符串 <=500；超限写 artifact）

#### Raw Attachments
- context.json / smoke_result.json / trace.zip / video.webm（如有）
- 其他 artifacts 统一入口
- 仅展示下载/路径，不直接渲染巨大 JSON

## 3. 命名与维护规则

### 3.1 Step 命名规范

`{domain}.{verb}.{object}`

示例：
- navigate.goto.url
- wait.dialog.visible
- query.fill.field
- table.read.snapshot
- crud.create.submit
- crud.delete.confirm

### 3.2 ErrorItem context 统一键

- url
- selector
- expected
- actual
- timeout_ms
- table_id
- column_key
- field_name
- dialog_title

### 3.3 长期维护策略

- 在仓库内固定 `docs/report_schema_v1.md` 作为契约
- ReportContext 的 `to_dict()` 输出必须与 schema 对齐
- 渲染器（to_html_details）仅依赖 schema，不依赖业务页面差异
- 大对象禁止直接塞入 steps.data（> 20 items 或 > 2KB 必须 artifact）
- table snapshot 仅保留 preview（默认 3 行，可配置）
- 查询一致性只保留摘要（失败字段名 + 前 20 条样本），全量写 artifact
- 允许新增 result.checks.* 子结构与 artifacts.kind 类型
- 不允许新增详情折叠块名称（保持 6 块固定结构）

## 4. 最小必填集（强约束）

每条用例至少必须输出：
- schema_version/run_id/work_id/test_id/nodeid
- page.menu_path（或 display_name）
- env.base_url/browser/headless/viewport
- actions.declared/executed
- result.status/stage/reason_code/message/duration_ms
- steps（至少 3 条：navigate、核心动作、结束/失败）
- errors（失败时）
- artifacts（失败时至少 1 张截图）
