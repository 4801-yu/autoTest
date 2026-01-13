# 重复与风险点清单（仅问题描述）

## A. 重复 selector / XPath 规则
1. **按钮查找策略多处并存**
   - 代表性路径：`utils/element/element_finder.py::find_button()`、`tests/test_base.py::_find_button()`、`utils/element/element_actions.py::click_button()`、`utils/ui/capability_probe.py::_by_button_text()`
   - 风险原因：同类按钮匹配规则/优先级不同，导致同一页面下按钮定位不一致。
   - 影响范围：CRUD/Smoke/Query 全流程按钮点击（新增/编辑/删除/查询/重置）。

2. **错误/成功提示选择器多处定义**
   - 代表性路径：`tests/test_base.py::_check_error_notification()`、`utils/element/element_finder.py::get_validation_error()`、`utils/ui/notification.py::NotificationAsserts`
   - 风险原因：提示组件口径不一致时易出现漏报/误报。
   - 影响范围：所有提交动作后的断言与错误提示判断。

## B. 多套等待逻辑
3. **等待策略层级重复**
   - 代表性路径：`utils/ui/waiter.py`、`utils/element/element_finder.py::wait_*`、`utils/element/wait_strategies.py::WaitManager`
   - 风险原因：超时参数与等待条件不统一，导致定位等待与页面等待“互相覆盖”。
   - 影响范围：导航、表格加载、弹窗交互、查询刷新。

4. **表格稳定性等待与通用等待重复**
   - 代表性路径：`utils/ui/query_check.py::_wait_for_table_refresh/_wait_for_table_stable()` 与 `Waiter.wait_for_table_loading()`
   - 风险原因：表格刷新检测逻辑多套并存，排错成本高。
   - 影响范围：QueryCheck、CRUD 表格断言。

## C. 多套表格解析
5. **表格工具多版本共存**
   - 代表性路径：`utils/ui/table_utils.py` 与 `utils/ui/table.py::TableView`
   - 风险原因：TableView 未被引用，但与 TableUtils 功能重叠，维护口径不统一。
   - 影响范围：表格相关扩展与未来复用。

## D. 多套表单处理
6. **表单处理链路重复**
   - 代表性路径：`utils/ui/form_utils.py`、`utils/ui/form_handler.py`、`utils/ui/form_controls/*`
   - 风险原因：FormHandler 内部调用 FormUtils；另有 form_controls 骨架未接入，形成多条能力链。
   - 影响范围：新增/更新/查询/配置类流程的表单填写。

7. **查询表单与通用表单逻辑分离**
   - 代表性路径：`utils/ui/query_panel.py` 与 `FormHandler/FormUtils`
   - 风险原因：查询面板使用独立控件识别逻辑，字段定位策略不统一。
   - 影响范围：QueryFlow/QueryChecker 查询字段输入与重置。

## E. 配置与结果落盘口径不一致
8. **报告/日志输出目录口径并存**
   - 代表性路径：`pytest.ini`（`reports/html_reports/report.html`、`logs/test_logs/pytest.log`）与 `config/settings.py`（`output/results`、`output/logs`）
   - 风险原因：报告与日志分散，工件归档路径不统一。
   - 影响范围：测试结果归档、失败排查与 CI 产物收集。

9. **运行参数入口与配置未闭环**
   - 代表性路径：`scripts/run_tests.py` 传入 `--env/--headless/--slow-mo/--retry/--workers`，但 `config/settings.py` 的 ENV 固定；`tests/conftest.py` 未声明对应 pytest 选项解析。
   - 风险原因：命令行参数与实际运行配置可能不一致，导致环境/浏览器策略与预期偏离。
   - 影响范围：任何通过脚本驱动的批量执行。

## F. 结构/契约风险
10. **BasePage 使用的 ElementFinder 接口未实现**
    - 代表性路径：`tests/pages/base_page.py` 调用 `finder.click/get_text/fill/select_option/wait_for_element`，而 `utils/element/element_finder.py` 未提供同名方法。
    - 风险原因：页面对象一旦被使用，可能触发 AttributeError。
    - 影响范围：LoginPage/BasePage 及潜在扩展页面对象。

11. **权限树/映射文件缺失时行为退化**
    - 代表性路径：`utils/data/permission_loader.py` 读取 `resources/trees/permission-tree.json`，`utils/data/mapping_loader.py` 读取/生成 unique_keys/unique_rules。
    - 风险原因：缺失文件将导致页面列表为空或触发运行期写文件的副作用。
    - 影响范围：Smoke 与 CRUD 用例数据生成。

12. **失败截图逻辑重复**
    - 代表性路径：`tests/conftest.py` 中 `setup_test` 与 `pytest_runtest_makereport` 都进行失败截图。
    - 风险原因：重复工件、截图数量膨胀与潜在覆盖。
    - 影响范围：失败用例的 artifacts 目录与报告详情。
