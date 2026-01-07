# 自动化测试框架

✨ 核心特性

🚀 现代化技术栈

Playwright（同步 API）

pytest + fixture 驱动

支持并发执行（pytest-xdist）

🎨 多前端框架适配

Element UI / Element Plus

Ant Design

VXE Table

支持混合页面

🧠 零/极少页面配置

运行时扫描页面结构

自动识别字段、控件类型、必填规则

自动推断表格列与校验提示

🧩 通用输入控件测试体系

必填校验（正向 / 负向）

文本 / 数字 / 日期 / 下拉 / 树形控件

边界值 / 非法值 / 清空 / 搜索

可批量参数化执行

🔧 智能元素定位

多策略定位（文本 / 结构 / role / fallback）

自动重试与等待策略

有效降低 UI 波动带来的失败率

🔄 自修复执行机制

保存失败 → 读取校验提示 → 自动补齐字段 → 重试

适配动态必填、后端校验规则

📊 完整验证链路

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

框架采用 四层解耦架构：

tests（测试表达层）
   ↑
engine（用例引擎层）
   ↑
introspect（UI 自发现层）
   ↑
utils（基础能力层）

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
│   ├── specs/                      # 生产级测试用例
│   │   ├── crud/                   # CRUD 流程用例
│   │   │   ├── test_create.py
│   │   │   ├── test_read.py
│   │   │   ├── test_update.py
│   │   │   ├── test_delete.py
│   │   │   └── test_export.py
│   │   │
│   │   └── inputs/                 # 输入控件通用用例体系
│   │       ├── test_required.py    # 必填字段验证
│   │       ├── test_text.py        # 文本输入
│   │       ├── test_numeric.py     # 数字输入
│   │       ├── test_date.py        # 日期/时间
│   │       ├── test_select_single.py
│   │       ├── test_select_multi.py
│   │       ├── test_tree_select.py
│   │       └── test_clear.py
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
│   │   ├── element_actions.py
│   │   └── wait_strategies.py
│   │
│   ├── ui/                         # UI 通用组件能力
│   │   ├── form_handler.py
│   │   ├── form_utils.py
│   │   ├── table_utils.py
│   │   └── dialog_utils.py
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
├── data/
│   ├── test_data/
│   ├── fixtures/
│   └── schemas/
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
