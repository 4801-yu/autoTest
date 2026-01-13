# 项目设计与测试流程白皮书（架构总览）

## 1. 项目目标与范围
- 目标：基于 pytest + Playwright（同步 API）的 UI 自动化测试框架，覆盖全站核心业务的 CRUD/查询/配置变更/Smoke 健康检查。
- 范围：
  - Smoke：全站页面权限树扫描与 CRUDQ 快速健康检查。
  - CRUD：新增/查询/更新/删除通用业务流。
  - Query/Query Config：查询表单字段一致性与查询配置变更/恢复。
  - Export：存在导出流程能力（通过页面导出按钮/下载）。

## 2. 项目目录树（3~4 层）与用途说明
```
.
├── config/                       # 运行配置：环境、浏览器、测试与元素配置
├── flows/                        # 业务流编排（CRUD/查询/配置/Smoke）
├── pages/                        # 页面对象骨架（通用/占位）
│   └── common/                   # 常用页面骨架（列表/配置）
├── resources/                    # 资源与用例数据
│   ├── cases/                    # YAML 用例数据（CRUD/查询/删除/更新/配置）
│   │   ├── create/               # 新增用例
│   │   ├── delete/               # 删除用例
│   │   ├── query/                # 查询用例
│   │   ├── query_config/         # 查询配置用例
│   │   └── update/               # 更新用例
│   ├── pages/                    # 页面映射/规则
│   │   └── mappings/             # unique_keys/unique_rules 等页面规则
│   ├── storage/                  # 存储态（登录态）
│   ├── trees/                    # 权限树（permission-tree.json）
│   └── fixtures/                 # 额外静态数据（若有）
├── scripts/                      # 运行/辅助脚本入口
├── tests/                        # pytest 用例与基类/fixture
│   ├── pages/                    # 测试侧页面对象（BasePage/LoginPage）
│   ├── fixtures/                 # 夹具与测试数据（若有）
│   ├── specs/                    # CRUD/Query/Config 标准用例
│   ├── smoke/                    # 全站 Smoke
│   └── examples/                 # 示例用例
└── utils/                        # 基础工具层
    ├── browser/                  # 浏览器管理（Sync/Async）
    ├── data/                     # 数据/用例/权限树加载与生成
    ├── element/                  # 元素定位/动作/等待策略
    ├── ui/                       # UI 组件适配（表格/表单/弹窗/通知/查询）
    │   ├── asserts/              # 断言适配层（骨架）
    │   └── form_controls/        # 表单控件适配层（骨架）
    └── reports/                  # 报告上下文
```

## 3. 入口文件/执行入口（pytest、scripts、生成器）
### 3.1 pytest 入口
- `pytest.ini`：pytest 配置、默认测试路径、HTML 报告输出路径、日志位置。
- `tests/conftest.py`：
  - fixture：浏览器启动（session）、context/page（function）
  - fixture：ElementFinder / ElementActions / LoginPage 注入
  - hook：pytest_html 结果表扩展、pytest_runtest_makereport（失败截图、ReportContext）

### 3.2 scripts 入口
- `scripts/run_tests.py`：命令行驱动 pytest（suite/env/headless/slow-mo/retry/workers/html）
- `scripts/login_to_get_localStorage.py`：通过 Playwright 生成 storage_state（登录态）
- `init_project.ps1`：初始化脚本（环境/依赖准备）

### 3.3 生成器/用例入口
- `utils/data/unique_scanner.py`：从权限树生成 `resources/pages/mappings/unique_keys.yaml`
- `utils/data/mapping_loader.py`：读取 unique_keys/unique_rules，并在缺失时触发生成
- `utils/data/case_loader.py`：读取 YAML 用例并参数化

## 4. 分层架构（Mermaid）
```mermaid
flowchart TB
  subgraph Tests[tests 层]
    T1[pytest 用例
- tests/specs
- tests/smoke
- tests/examples]
    T2[BaseTest]
    T3[conftest fixtures/hooks]
  end

  subgraph Flows[flows 层]
    F1[CreateFlow / UpdateFlow / DeleteFlow / QueryFlow]
    F2[QueryConfigFlow]
    F3[SmokeFlow]
  end

  subgraph Utils[utils 层]
    U1[element/*
ElementFinder/Actions/Wait]
    U2[ui/*
FormHandler/TableUtils/DialogUtils/Waiter]
    U3[data/*
Case/Permission/Mapping/DataFactory]
    U4[browser/*
SyncBrowserManager]
    U5[reports/*
ReportContext]
    U6[config/*
settings/test_config]
  end

  subgraph Playwright[Playwright 同步 API]
    P1[Browser/Context/Page]
  end

  T1 --> T2 --> F1
  T1 --> F3
  T3 --> T2
  F1 --> U2
  F3 --> U2
  T2 --> U1
  U1 --> P1
  U2 --> P1
  U4 --> P1
  U3 --> T1
  U5 --> T3
  U6 --> T2
```

## 5. 核心设计点（至少 20 条）
1. 采用 pytest 作为运行框架，统一入口在 `pytest.ini` 与 `tests/conftest.py`。
2. 浏览器生命周期通过 `SyncBrowserManager` 统一管理，fixture 级别进行复用与关闭。
3. 默认浏览器/URL/路径等配置集中在 `config/settings.py`，使用 `utils/paths.py` 统一资源/输出路径口径。
4. 测试配置（超时、重试、截图、CRUD 开关）由 `config/test_config.py` 管理。
5. 元素定位抽象为 `ElementFinder`，对 CSS/XPath/Text/Role/Label 等多策略统一封装。
6. 元素操作抽象为 `ElementActions`，补齐常见 UI 操作（点击/输入/拖放/上传）。
7. 等待策略拆分为两层：
   - `utils/ui/Waiter`：页面/表格/弹窗的统一等待。
   - `utils/element/wait_strategies.py`：策略化等待（指数退避/轮询等）。
8. 表格解析封装在 `TableUtils`，兼容 Element UI/VXE/普通表格结构。
9. 表单处理采用 `FormUtils` + `FormHandler` 双层策略：先按标签定位，不行再智能识别。
10. CRUD 业务流由 flows 层驱动，BaseTest 提供 `_table_utils/_form_handler/_dialog_utils` 作为统一依赖。
11. SmokeFlow 结合权限树 PageSpec，对“声明能力 vs UI 可见能力”进行探测比对。
12. QueryChecker 对查询表单字段与表格列进行一致性校验与抽样查询验证。
13. 弹窗逻辑统一在 DialogUtils，兼容 el-dialog / el-drawer / vxe-modal / ant-modal。
14. 消息确认框专门由 MessageBox 适配，支持 “确认/取消”。
15. 通知类断言由 NotificationAsserts 封装，便于错误/成功提示读取。
16. ReportContext 作为测试元数据与工件聚合模型，与 pytest-html hook 集成。
17. 工作目录结构以 work_id 为批次根目录，按 test_id 聚合 artifacts/context.json。
18. YAML 用例加载入口统一为 `load_cases`，支持目录递归并生成稳定 id/name。
19. 业务数据生成有多层：DataFactory（面向页面字段）+ DataGenerator（面向实体/随机数据）。
20. 登录逻辑封装为 LoginPage，支持多语言 placeholder 与多类成功校验。
21. BaseTest 导航策略采用 “query_path 直达优先 + 菜单回退 + 重试”，降低路径不稳定导致的失败。
22. BaseTest 提供统一的提交与提示校验策略（提交按钮查找 + 错误提示识别）。

## 6. 风险点概览（高/中/低）
- 高风险：入口参数与配置未完全生效/重复逻辑并存/基础类与工具契约不一致。
- 中风险：多套等待/表单/表格解析同时存在，维护成本高。
- 低风险：骨架/占位模块未接入但已暴露在结构中，容易产生误用。
