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
├── config/ # 配置目录
│ ├── init.py
│ ├── settings.py # 主配置文件
│ ├── test_config.py # 测试配置
│ ├── element_config.py # 元素定位配置
│ └── data_config.py # 测试数据配置
├── tests/ # 测试目录
│ ├── init.py
│ ├── conftest.py # pytest 夹具配置
│ ├── test_base.py # 基础测试类
│ ├── examples/ # 测试用例示例
│    │ ├── test_crud.py # CRUD 编排基类
│    │ ├── test_create.py # 新增功能测试
│    │ ├── test_read.py # 查询功能测试
│    │ ├── test_update.py # 更新功能测试
│    │ ├── test_delete.py # 删除功能测试
│    │ ├── test_export.py # 导出功能测试
│ ├── pages/ # 页面对象模型
│ │ ├── init.py
│ │ ├── base_page.py # 基础页面类
│ │ ├── login_page.py # 登录页面
│ │ └── [其他页面类]
│ └── fixtures/ # 测试夹具
│ ├── init.py
│ ├── data_fixtures.py # 数据夹具
│ └── browser_fixtures.py # 浏览器夹具
├── utils/ # 工具模块
│ ├── init.py
│ ├── browser/ # 浏览器相关
│ │ ├── init.py
│ │ ├── browser_manager.py # 浏览器管理器
│ │ └── driver_helper.py # 驱动助手
│ ├── element/ # 元素操作相关
│ │ ├── init.py
│ │ ├── element_finder.py # 元素查找器
│ │ ├── element_actions.py # 元素操作
│ │ └── wait_strategies.py # 等待策略
│ ├── data/ # 数据相关
│ │ ├── init.py
│ │ ├── data_loader.py # 数据加载器
│ │ ├── data_generator.py # 数据生成器
│ │ └── data_validator.py # 数据验证器
│ ├── ui/ # UI 相关
│ │ ├── init.py
│ │ ├── form_handler.py # 表单处理器
│ │ ├── form_utils.py # 表单工具
│ │ ├── table_utils.py # 表格工具
│ │ ├── dialog_utils.py # 弹窗工具
│ │ └── testing/ # UI 测试能力
│ │   ├── base_tester.py # 基础测试器
│ │   ├── create_tester.py # 创建测试器
│ │   ├── read_tester.py # 查询测试器
│ │   ├── update_tester.py # 更新测试器
│ │   └── delete_tester.py # 删除测试器
│ ├── api/ # API 相关
│ │ ├── init.py
│ │ ├── api_client.py # API 客户端
│ │ └── api_validator.py # API 验证器
│ ├── logger.py # 日志配置
│ ├── decorators.py # 装饰器
│ ├── helpers.py # 通用助手
│ └── constants.py # 常量定义
├── data/ # 测试数据
│ ├── test_data/ # 测试用例数据
│ │ ├── create_data/ # 新增测试数据
│ │ ├── query_data/ # 查询测试数据
│ │ └── export_data/ # 导出测试数据
│ ├── fixtures/ # 测试夹具数据
│ └── schemas/ # 数据模式定义
├── reports/ # 测试报告
│ ├── html_reports/ # HTML 报告
│ ├── json_reports/ # JSON 报告
│ └── screenshots/ # 截图
├── logs/ # 日志文件
│ ├── test_logs/ # 测试日志
│ └── error_logs/ # 错误日志
├── scripts/ # 脚本文件
│ ├── run_tests.py # 测试运行脚本
│ ├── setup_env.py # 环境设置脚本
│ └── generate_data.py # 数据生成脚本
├── requirements.txt # Python 依赖
├── pytest.ini # pytest 配置
├── .env.example # 环境变量示例
├── README.md # 项目说明
└── .gitignore # Git 忽略文件
