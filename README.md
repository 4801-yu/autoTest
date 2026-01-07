# 自动化测试框架

基于 Playwright + pytest 的现代化Web自动化测试框架，支持Element UI、VXE Table等前端框架。

## 特性

- 🚀 **现代化技术栈**: 基于 Playwright + pytest
- 🎨 **多前端框架支持**: Element UI、VXE Table、Ant Design 等
- 📁 **模块化设计**: 清晰的目录结构和模块划分
- 🔧 **智能元素定位**: 混合定位策略，提高稳定性
- 📊 **完整测试覆盖**: CRUD操作、数据验证、API测试
- 📈 **丰富报告**: HTML、JSON、Allure 报告
- 🔄 **并发执行**: 支持并行测试执行
- 🛡️ **错误处理**: 智能重试、失败截图
- 🔌 **可扩展**: 易于添加新的页面和测试用例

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
