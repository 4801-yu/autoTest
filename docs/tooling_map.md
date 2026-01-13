# 工具类分布与依赖地图

## 1. 工具类分布总表（模块 -> 文件 -> 类/函数 -> 职责）

### 1.1 元素定位（finder）
| 模块 | 文件 | 类/函数 | 主要职责 | 输入/输出契约 | 调用方（文件列表） |
|---|---|---|---|---|---|
| utils.element | `utils/element/element_finder.py` | `ElementFinder.find_one(selector, by, **kwargs)` | 统一定位单个元素，支持 css/xpath/text/role/label/placeholder | 输入：选择器+定位方式；输出：`Locator`（找不到抛异常） | `tests/conftest.py`, `tests/pages/base_page.py`, `tests/pages/login_page.py`, `utils/ui/*`, `utils/element/element_actions.py` |
| utils.element | `utils/element/element_finder.py` | `ElementFinder.find_all(...)` | 批量定位 | 输出：`List[Locator]` | 同上 |
| utils.element | `utils/element/element_finder.py` | `find_button(text)` | 按钮文本与策略组合查找 | 输出：`Locator` 或 `None` | `utils/ui/table_utils.py`, `utils/element/element_finder.py`（内部调用） |
| utils.element | `utils/element/element_finder.py` | `wait_until_visible/hidden` | 元素可见性等待 | 输出：`bool` | `utils/element/element_finder.py`（内部） |
| utils.element | `utils/element/element_finder.py` | `exists/is_enabled/is_checked` | 元素状态检查 | 输出：`bool` | `tests/pages/base_page.py`（通过 finder 使用） |
| utils.element | `utils/element/element_finder.py` | `create_element_finder(page, config=None)` | 创建 ElementFinder | 输出：`ElementFinder` | `tests/conftest.py` |

### 1.2 元素动作（actions）
| 模块 | 文件 | 类/函数 | 主要职责 | 输入/输出契约 | 调用方（文件列表） |
|---|---|---|---|---|---|
| utils.element | `utils/element/element_actions.py` | `ElementActions.click/fill/type/...` | 常见元素动作封装 | 输入：selector/by；输出：`None` 或异常 | `tests/conftest.py`, `utils/ui/query_check.py`（通过 BaseTest.actions） |
| utils.element | `utils/element/element_actions.py` | `ElementActions.click_button(text, exact=True)` | 文本按钮点击 | 输出：`bool` | `utils/ui/query_check.py` |
| utils.element | `utils/element/element_actions.py` | `ElementActions.get_table_data(...)` | 表格读取（转交 TableUtils） | 输出：`List[Dict[str,str]]` | （供测试/工具复用） |

### 1.3 等待策略（wait）
| 模块 | 文件 | 类/函数 | 主要职责 | 输入/输出契约 | 调用方（文件列表） |
|---|---|---|---|---|---|
| utils.ui | `utils/ui/waiter.py` | `Waiter.wait_for_page_loading/ wait_for_table_loading/ wait_for_dialog` | 页面/表格/弹窗统一等待 | 输出：`None`/`bool` | `tests/test_base.py`, `tests/pages/base_page.py`, `utils/ui/dialog_utils.py`, `utils/ui/table_utils.py` |
| utils.element | `utils/element/wait_strategies.py` | `WaitManager.wait_for(...)` | 策略化等待（指数退避/轮询） | 输出：`bool` | （通用模块，目前未见直接调用） |
| utils.element | `utils/element/wait_strategies.py` | `wait_for_element/text/url/...` | 快捷等待 | 输出：`bool` | （通用模块，目前未见直接调用） |

### 1.4 表格解析（table）
| 模块 | 文件 | 类/函数 | 主要职责 | 输入/输出契约 | 调用方（文件列表） |
|---|---|---|---|---|---|
| utils.ui | `utils/ui/table_utils.py` | `TableUtils.get_table_data(table_selector=None)` | 统一表格数据抽取 | 输出：`List[Dict[str,str]]` | `tests/test_base.py`, `flows/*`, `utils/ui/query_check.py`, `utils/element/element_actions.py` |
| utils.ui | `utils/ui/table_utils.py` | `TableUtils.get_column_meta(table)` | 表头解析（ColumnMeta） | 输出：`ColumnMeta` | `utils/ui/query_check.py`, `tests/smoke/test_smoke_crud.py` |
| utils.ui | `utils/ui/table_utils.py` | `find_row_by_data/search/select_row/click_row_action` | 行选择与行内操作 | 输出：`int|None` 或 `bool` | `flows/*`, `tests/test_base.py` |
| utils.ui | `utils/ui/table.py` | `TableView` | vxe-table 视图骨架 | 输出：`Locator`/`str` | 当前未见直接调用 |

### 1.5 表单处理/字段抽取（form）
| 模块 | 文件 | 类/函数 | 主要职责 | 输入/输出契约 | 调用方（文件列表） |
|---|---|---|---|---|---|
| utils.ui | `utils/ui/form_utils.py` | `FormUtils.fill_form_by_labels(form_data, container)` | 按标签填表单 | 输出：`Dict[label->value]` | `utils/ui/form_handler.py`, `utils/element/element_actions.py`, `utils/ui/dialog_utils.py` |
| utils.ui | `utils/ui/form_handler.py` | `FormHandler.fill_form(form_data, container)` | 兼容式填表单（策略兜底） | 输出：`Dict[label->value]` | `flows/*`, `tests/test_base.py` |
| utils.ui | `utils/ui/form_handler.py` | `fill_form_smart(container)` | 智能识别字段填充 | 输出：`Dict[label->value]` | `flows/*`, `flows/smoke_flow.py` |
| utils.ui | `utils/ui/query_panel.py` | `QueryPanel.set_field/submit/reset` | 查询面板字段操作 | 输出：`None` | `flows/query_flow.py`, `utils/ui/query_check.py` |
| utils.ui | `utils/ui/form_controls/*` | `TextInput/Select/DatePicker/...` | 表单控件骨架 | 输出：`None`（TODO） | 当前未见直接调用 |

### 1.6 CRUD 编排/Runner（crud）
| 模块 | 文件 | 类/函数 | 主要职责 | 输入/输出契约 | 调用方（文件列表） |
|---|---|---|---|---|---|
| tests | `tests/test_base.py` | `BaseTest.navigate_to/_submit_dialog/_table_utils` | 测试导航/提交/通用操作 | 输出：`bool/tuple` | `flows/*`, `tests/specs/*`, `tests/smoke/test_smoke_crud.py` |
| flows | `flows/create_flow.py` | `CreateFlow.run(case_data)` | 新增流程 | 输出：`Dict`（crud result） | `tests/specs/test_case_create.py` |
| flows | `flows/update_flow.py` | `UpdateFlow.run(case_data)` | 更新流程 | 输出：`Dict` | `tests/specs/test_case_update.py` |
| flows | `flows/delete_flow.py` | `DeleteFlow.run(case_data)` | 删除流程 | 输出：`Dict` | `tests/specs/test_case_delete.py` |
| flows | `flows/query_flow.py` | `QueryFlow.run(case_data)` | 查询流程 | 输出：`Dict` | `tests/specs/test_case_query.py` |
| flows | `flows/query_config_flow.py` | `QueryConfigFlow.run(case_data)` | 查询配置流程 | 输出：`Dict` | `tests/specs/test_case_query_config.py` |
| flows | `flows/smoke_flow.py` | `SmokeFlow.run_page(spec, soft_fail)` | 全站 Smoke 探测 | 输出：`SmokePageResult` | `tests/smoke/test_smoke_crud.py` |

### 1.7 日志/结果/报告（logger/result/report）
| 模块 | 文件 | 类/函数 | 主要职责 | 输入/输出契约 | 调用方（文件列表） |
|---|---|---|---|---|---|
| utils | `utils/logger.py` | `get_logger(name)` | 统一日志配置 | 输出：`logging.Logger` | 项目内广泛使用 |
| utils.reports | `utils/reports/report_context.py` | `ReportContext` | 结果上下文、工件管理 | 输出：`context.json` | `tests/conftest.py`, `tests/smoke/test_smoke_crud.py` |
| tests | `tests/conftest.py` | `pytest_runtest_makereport` | 失败截图与报告写入 | 输出：pytest-html extra + artifacts | pytest hook |
| config | `config/test_config.py` | `TestConfig.get_path` | 输出目录映射 | 输出：`Path` | `tests/test_base.py` |

## 2. 依赖关系图（Mermaid）
```mermaid
flowchart LR
  Tests[tests/*] --> Flows[flows/*]
  Tests --> BaseTest[tests/test_base.py]
  Flows --> UIUtils[utils/ui/*]
  Flows --> DataUtils[utils/data/*]
  BaseTest --> Element[utils/element/*]
  BaseTest --> UIUtils
  UIUtils --> Element
  Element --> Playwright[playwright.sync_api]
  Browser[utils/browser/*] --> Playwright
  Reports[utils/reports/*] --> Tests
  Config[config/*] --> BaseTest
  Config --> Browser
```

## 3. 工具类职责边界/禁止事项（基于现有依赖关系的边界描述）
> 说明：以下“禁止事项”是根据当前依赖层级与引用关系抽取的**既有边界**，用于描述模块职责，非重构建议。

- **utils 层（element/ui/data/browser/reports）**
  - 职责：封装 Playwright 细节、数据加载/生成、报告上下文。
  - 边界：目前未见 utils 直接依赖 `tests/` 或 `flows/`；对外以工具类/函数暴露。

- **flows 层**
  - 职责：编排业务流程（CRUD/Query/Smoke），通过 BaseTest 提供的工具访问 UI。
  - 边界：依赖 `utils/*` 与 `tests/test_base.py` 的能力，不直接操作 pytest 运行机制。

- **tests 层**
  - 职责：用例参数化、调用 flows、保存结果、断言/失败处理。
  - 边界：不直接写 DOM 细节（更多通过 BaseTest + utils/ui 访问）。

- **element/ui 子层**
  - ElementFinder/Actions：聚焦单元素定位与操作，不负责业务逻辑或断言。
  - UI Utils（Table/Form/Dialog/Query）：聚焦组件级操作，不负责测试编排。

- **reports 子层**
  - 仅负责上下文数据结构与 artifacts 落盘，不负责业务逻辑与 UI 操作。
