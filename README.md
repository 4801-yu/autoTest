UI 行为验证

表格回显验证

（可选）数据库字段类型 / 长度 / 精度校验

📈 丰富测试报告

JSON / HTML 报告

Allure 集成

失败自动截图与日志留存

🔌 强扩展性

新页面基本无需写 schema

新控件类型通过模板扩展

新验证能力以插件方式接入

🧱 整体架构设计

框架采用四层解耦架构（当前重构阶段以分层目录为准）：

CaseSpec 数据驱动层（resources/cases + tests/specs）
   ↑
业务能力编排层（flows）
   ↑
UI 组件能力层（utils/ui）
   ↑
Core 基础设施层（utils/browser、utils/element、utils/form 等）

## 项目结构
project/
├── config/                         # 全局配置
│   ├── __init__.py
│   ├── settings.py                 # 环境 / 浏览器 / 登录配置
│   ├── test_config.py              # 测试行为配置（重试/抽样/并发）
│   ├── element_config.py           # 元素定位策略配置
│   └── data_config.py              # 数据生成与校验配置
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                 # pytest 全局 fixture 装配
│   │
│   ├── fixtures/                   # fixture 分层装配
│   │   ├── __init__.py
│   │   ├── browser_fixtures.py     # browser / context / page
│   │   ├── data_fixtures.py        # 测试数据
│   │   └── ui_fixtures.py          # UIContext / input_runner
│   │
│   ├── specs/                      # CaseSpec 测试入口
│   │   ├── test_case_query.py
│   │   ├── test_case_create.py
│   │   ├── test_case_update.py
│   │   ├── test_case_delete.py
│   │   ├── test_case_query_config.py
│   │   └── test_case_components.py
│   │
│   ├── smoke/                      # 冒烟测试
│   │   ├── test_smoke_main_paths.py
│   │   └── test_smoke_crud.py
│   │
│   └── examples/                   # 示例/演示用例（默认不跑）
│       ├── demo_create.py
│       └── demo_read.py
│
├── utils/
│   ├── __init__.py
│   │
│   ├── browser/                    # 浏览器管理
│   │   ├── browser_manager.py
│   │   └── driver_helper.py
│   │
│   ├── element/                    # 元素定位与操作
│   │   ├── element_finder.py
│   │   └── __init__.py
│   │
│   ├── ui/                         # UI 通用组件能力
│   │   ├── form_utils.py
│   │   ├── table_utils.py
│   │   └── dialog_utils.py
│   │   ├── waiter.py
│   │   ├── capability_probe.py
│   │   ├── notification.py
│   │   ├── query_panel.py
│   │   └── asserts/
│   │
│   ├── introspect/                 # UI 自发现层（新增）
│   │   ├── field_scanner.py        # 字段/控件/必填扫描
│   │   ├── validation_reader.py    # 校验提示读取
│   │   └── ui_profile.py           # Element / Ant 适配
│   │
│   ├── engine/                     # 用例引擎层（新增）
│   │   ├── result_model.py         # TestResult / StepResult
│   │   ├── value_factory.py        # 自动值生成
│   │   ├── case_templates.py       # 输入控件用例模板
│   │   └── case_runner.py          # 用例执行与反馈回路
│   │
│   ├── db/                         # 可选 DB 校验插件
│   │   ├── db_client.py
│   │   └── db_assertions.py
│   │
│   ├── api/                        # API 测试
│   │   ├── api_client.py
│   │   └── api_validator.py
│   │
│   ├── logger.py
│   ├── decorators.py
│   ├── helpers.py
│   └── constants.py
│
├── flows/                          # 业务能力编排层
│   ├── create_flow.py
│   ├── update_flow.py
│   ├── delete_flow.py
│   ├── query_flow.py
│   └── query_config_flow.py
│
├── pages/                          # 页面对象层
│   ├── base_page.py
│   └── common/
│       ├── list_page.py
│       └── config_page.py
│
├── resources/                      # 数据驱动资源
│   ├── pages/
│   │   ├── routes.json
│   │   └── mappings/
│   │       ├── form_to_table.yaml
│   │       └── unique_keys.yaml
│   ├── cases/
│   │   ├── query/
│   │   ├── create/
│   │   ├── update/
│   │   ├── delete/
│   │   ├── query_config/
│   │   └── components/
│   └── fixtures/
│       ├── accounts.yaml
│       └── seed_data.yaml
│
├── reports/
│   ├── html_reports/
│   ├── json_reports/
│   └── screenshots/
│
├── logs/
│   ├── test_logs/
│   └── error_logs/
│
├── scripts/
│   ├── run_tests.py
│   ├── setup_env.py
│   └── generate_data.py
│
├── requirements.txt
├── pytest.ini
├── .env.example
├── README.md
└── .gitignore

## 新版 UI 工具示例

```python
from utils.element import ElementFinder
from utils.ui import CapabilityProbe, Waiter, FormUtils, DialogUtils, TableUtils, QueryPanel, Notification
from utils.reports.report_context import ReportContext

probe = CapabilityProbe(page)
report = ReportContext(work_id="demo", test_id="demo", nodeid="demo")
finder = ElementFinder(page, probe, report=report)
waiter = Waiter(page, finder, probe, report=report)
form = FormUtils(page, finder, waiter, probe, report=report)
notification = Notification(page, finder, waiter, report=report)
dialog = DialogUtils(page, finder, waiter, form, probe, notification, report=report)
table = TableUtils(page, finder, waiter, probe, report=report)
panel = QueryPanel(page, finder, waiter, form, probe, report=report)

panel.set("名称", "示例")
panel.submit()
waiter.table_ready()
rows = table.get_rows()
```

## 性能策略与超时预算

为降低单条用例耗时并保留稳定性，本项目采用“预算式等待 + 短路 + 短轮询”的统一等待策略：

- **快速就绪判定（1-2s）**：优先判定弹窗关闭/表格可见/加载遮罩消失等“即可继续”的条件。
- **预算式等待（10-15s）**：在预算内轮询多个条件，任一满足即返回；超时即失败并给出诊断上下文（criteria、表格快照、分页信息等）。
- **禁止默认长等待**：长等待仅在调用方明确传入更大 timeout 时才允许。
- **每次等待均可观测**：所有等待会记录到 ReportContext，报告中输出每个 Stage 内 Top3 的等待耗时与诊断字段（url/selector/error）。

默认预算与参数在 `config/test_config.py::TestConfig.WAIT` 中集中配置，常用项如下：

- `fast_timeout_ms`: 快速判定窗口（默认 1500ms）
- `short_timeout_ms`: 通用短轮询上限（默认 12000ms）
- `submit_budget_ms` / `delete_budget_ms` / `verification_budget_ms` / `capability_budget_ms`
- `page_ready_timeout_ms` / `table_ready_timeout_ms` / `dialog_ready_timeout_ms`
- `loading_gone_timeout_ms` / `refresh_timeout_ms` / `notification_timeout_ms`
- `find_row_limit` / `find_row_timeout_ms` / `find_row_poll_interval_ms`
- `verification_item_timeout_ms` / `verification_total_timeout_ms`

当出现删除/更新等动作后的校验失败时，报告会附带表格前几行快照与分页信息，便于快速定位是否由筛选/分页造成。若需回退或放宽预算，请在 `TestConfig.WAIT` 中调整对应项。

## 已删除的冗余模块（迁移至新入口）

- utils/element/element_actions.py
- utils/element/wait_strategies.py
- utils/ui/form_handler.py
- utils/ui/form_controls/*
- utils/ui/dialog.py
- utils/ui/message_box.py
- utils/ui/table.py
- utils/ui/query_check.py
