# 端到端功能测试流程（pytest + Playwright 同步）

## 1. 流程总览（时序步骤）
1) **收集页面清单/权限树 -> 生成 paths/cases**
   - 权限树入口：`utils/data/permission_loader.py::PermissionLoader.collect_page_specs()`
   - unique keys 生成：`utils/data/unique_scanner.py::UniqueScanner.generate_unique_keys()`（由 mapping_loader 触发）
   - 用例加载：`utils/data/case_loader.py::load_cases()`

2) **pytest 收集参数化用例**
   - CRUD 用例：`tests/specs/test_case_*.py` 使用 `@pytest.mark.parametrize(..., load_cases(...))`
   - Smoke 用例：`tests/smoke/test_smoke_crud.py` 使用 `PermissionLoader.collect_page_specs()`

3) **conftest fixture 启动浏览器/context/page**
   - `tests/conftest.py`：`browser_manager`（session） → `browser_context`（function） → `page`（function）
   - 默认超时注入：`page.set_default_timeout / set_default_navigation_timeout`

4) **登录/鉴权/菜单导航**
   - 登录：`tests/pages/login_page.py::LoginPage.login()`
   - 导航策略：`tests/test_base.py::BaseTest.navigate_to()`（query_path 直达 + 菜单回退）

5) **执行业务动作（查询/新增/编辑/删除/配置/导出）**
   - Create/Update/Delete/Query：`flows/*_flow.py::run(case_data)`
   - QueryConfig：`flows/query_config_flow.py::run(case_data)`
   - Smoke：`flows/smoke_flow.py::run_page(spec)`

6) **等待策略**
   - 页面/表格/弹窗统一等待：`utils/ui/waiter.py::Waiter.*`
   - 元素查找内置重试：`utils/element/element_finder.py` 中 `@retry` 装饰器
   - 查询校验内部表格稳定性等待：`utils/ui/query_check.py::_wait_for_table_refresh/_wait_for_table_stable`

7) **断言策略（表格/通知/弹窗）**
   - 表格断言：`utils/ui/table_utils.py::find_row_by_data/get_table_data`
   - 通知断言：`utils/ui/notification.py::NotificationAsserts`
   - BaseTest 提交后错误提示：`tests/test_base.py::_check_error_notification`

8) **结果落盘（work_id/artifacts）与 pytest-html 展示**
   - CRUD JSON 落盘：`tests/test_base.py::_save_crud_result()`
   - Smoke 结果：`tests/smoke/test_smoke_crud.py` 将 `SmokePageResult` 写入 `output/results/smoke/`
   - ReportContext：`utils/reports/report_context.py` + `tests/conftest.py` hook 写入 `context.json` 并注入 pytest-html

## 2. 关键函数入口映射（步骤 -> 入口函数）
- **用例/权限树入口**
  - `PermissionLoader.collect_page_specs()`（权限树页面列表）
  - `load_cases(path)`（YAML 用例）
- **浏览器启动与页面上下文**
  - `SyncBrowserManager.start()` / `create_context()` / `page.new_page()`
- **导航与登录**
  - `BaseTest.navigate_to(menu_path, query_path)`
  - `LoginPage.login(username, password)`
- **CRUD/Query/配置流**
  - `CreateFlow.run(case_data)`
  - `UpdateFlow.run(case_data)`
  - `DeleteFlow.run(case_data)`
  - `QueryFlow.run(case_data)`
  - `QueryConfigFlow.run(case_data)`
- **等待与表格同步**
  - `Waiter.wait_for_page_loading()`
  - `Waiter.wait_for_table_loading()`
  - `TableUtils.wait_for_table_load()`
- **断言与错误捕获**
  - `BaseTest._check_error_notification()`
  - `TableUtils.find_row_by_data()`
  - `NotificationAsserts.read_latest()`
- **报告与工件**
  - `get_report_context(item)` / `ReportContext.write_context()`
  - `pytest_html_results_table_*`（自定义列与详情）

## 3. 失败分级与恢复策略（实际行为）
- **硬失败（error）**
  - CRUD/Query/配置流中 `assert` 触发、或 `pytest.fail` 直接终止。
  - SmokeFlow 中 `errors` 触发 `pytest.fail`，阻断当前页面用例。

- **软失败（soft_fail）**
  - SmokeFlow 在“权限声明存在但 UI 未探测到入口”等场景记录 soft_fails，不直接 fail。
  - QueryChecker 对无法识别控件/无抽样数据等场景记录 soft_fails。

- **恢复/清理策略（当前存在的行为）**
  - Create/Update/Query/Delete 流程的 `finally` 块进行新增记录清理。
  - BaseTest/Conftest 在失败时截图并写入 report artifacts。
  - ElementFinder 的 `@retry` 提供定位级别的多次尝试。
