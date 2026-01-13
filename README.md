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
│   ├── element/                    # 元素定位中心
│   │   └── element_finder.py
│   │
│   ├── ui/                         # UI 通用组件能力
│   │   ├── waiter.py
│   │   ├── capability_probe.py
│   │   ├── notification.py
│   │   ├── dialog_utils.py
│   │   ├── form_utils.py
│   │   ├── table_utils.py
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

## 新工具入口示例

```python
from utils.element.element_finder import ElementFinder
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.waiter import Waiter
from utils.ui.form_utils import FormUtils
from utils.ui.dialog_utils import DialogUtils
from utils.ui.notification import Notification
from utils.ui.table_utils import TableUtils
from utils.ui.query_panel import QueryPanel

probe = CapabilityProbe(page)
finder = ElementFinder(page, probe, report=report_ctx)
waiter = Waiter(page, finder, probe, report=report_ctx)
notification = Notification(page, finder, waiter, report=report_ctx)
form = FormUtils(page, finder, waiter, probe, report=report_ctx)
dialog = DialogUtils(page, finder, waiter, form, probe, notification, report=report_ctx)
table = TableUtils(page, finder, waiter, probe, report=report_ctx)
query = QueryPanel(page, finder, waiter, form, probe, report=report_ctx)

waiter.page_ready()
query.set("名称", "示例")
query.submit()
rows = table.get_rows()
```

## 已移除的冗余模块

- utils/element/element_actions.py
- utils/element/wait_strategies.py
- utils/ui/form_handler.py
- utils/ui/form_controls/
- utils/ui/dialog.py
- utils/ui/message_box.py
- utils/ui/table.py
- utils/ui/query_check.py
