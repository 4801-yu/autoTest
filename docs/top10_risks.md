# Top 10 风险点（仅问题，不含改法）

1. **按钮查找策略多入口并存**
   - 触发条件：同页面存在多个同名按钮或 UI 文本变化。
   - 影响范围：CRUD/Smoke/Query 全流程按钮点击。
   - 证据：`utils/element/element_finder.py::find_button()`、`tests/test_base.py::_find_button()`、`utils/element/element_actions.py::click_button()`、`utils/ui/capability_probe.py::_by_button_text()`。

2. **等待策略重复，超时口径不一致**
   - 触发条件：页面加载慢或局部刷新频繁。
   - 影响范围：导航、表格加载、弹窗交互、查询刷新。
   - 证据：`utils/ui/waiter.py::Waiter.*`、`utils/element/element_finder.py::wait_*`、`utils/element/wait_strategies.py::WaitManager`。

3. **表格读取口径分散**
   - 触发条件：表格结构变化或 VXE/Element UI 混用。
   - 影响范围：CRUD 断言、Query 校验、Smoke 表头读取。
   - 证据：`utils/ui/table_utils.py::get_table_data()` 与 `utils/ui/table.py::TableView` 并存。

4. **表单填充链路多套并存**
   - 触发条件：表单控件类型复杂、字段标签不一致。
   - 影响范围：新增/更新/查询/配置类用例。
   - 证据：`utils/ui/form_handler.py::fill_form()` 与 `utils/ui/form_utils.py::fill_form_by_labels()`；`utils/ui/form_controls/*` 骨架存在但未接入。

5. **查询面板逻辑与通用表单逻辑分离**
   - 触发条件：查询控件类型变化（select/daterange）或布局变更。
   - 影响范围：QueryFlow、QueryChecker、Smoke Query 校验。
   - 证据：`utils/ui/query_panel.py` 与 `utils/ui/form_handler.py` 同时存在。

6. **BasePage/ElementFinder 接口契约不一致**
   - 触发条件：tests/pages/BasePage 被业务测试使用。
   - 影响范围：LoginPage 与页面对象层的稳定性。
   - 证据：`tests/pages/base_page.py` 调用 `finder.click/get_text/fill/select_option`，而 `utils/element/element_finder.py` 未提供同名方法。

7. **报告/日志输出口径分散**
   - 触发条件：CI 归档或人工排障需要统一输出。
   - 影响范围：pytest-html、日志收集与 artifacts 对齐。
   - 证据：`pytest.ini` 指向 `reports/html_reports` 与 `logs/test_logs`，`config/settings.py` 输出在 `output/` 下。

8. **脚本参数与配置未闭环**
   - 触发条件：通过 `scripts/run_tests.py` 传入 `--env/--headless/--slow-mo` 等参数。
   - 影响范围：实际浏览器/环境配置与预期不一致。
   - 证据：`scripts/run_tests.py` 参数传递与 `config/settings.py` 固定 `ENV`。

9. **失败截图与报告落盘逻辑重复**
   - 触发条件：用例失败时同时触发 fixture teardown 与 hook。
   - 影响范围：artifacts 膨胀/重复，报告噪音。
   - 证据：`tests/conftest.py::setup_test` 与 `pytest_runtest_makereport` 双重截图。

10. **权限树/映射缺失时行为退化**
    - 触发条件：`resources/trees/permission-tree.json` 或 mapping YAML 缺失。
    - 影响范围：Smoke 页面清单为空、CRUD 数据生成退化。
    - 证据：`utils/data/permission_loader.py::PermissionLoader._get_data()`、`utils/data/mapping_loader.py::load_unique_keys/load_unique_rules()`。
