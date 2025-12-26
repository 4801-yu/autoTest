"""
元素定位配置
"""


class ElementConfig:
    """元素定位配置类"""

    # Element UI 组件选择器
    ELEMENT_UI = {
        # 表单组件
        "form_item": ".el-form-item",
        "form_label": ".el-form-item__label",
        "form_content": ".el-form-item__content",

        # 输入框
        "input": ".el-input__inner",
        "textarea": ".el-textarea__inner",
        "input_number": ".el-input-number",

        # 选择器
        "select": ".el-select",
        "select_input": ".el-select .el-input__inner",
        "select_dropdown": ".el-select-dropdown",
        "select_option": ".el-select-dropdown__item",

        # 日期选择器
        "date_picker": ".el-date-editor",
        "date_input": ".el-date-editor .el-input__inner",
        "date_panel": ".el-picker-panel",

        # 开关
        "switch": ".el-switch",

        # 单选框
        "radio": ".el-radio",
        "radio_group": ".el-radio-group",
        "radio_button": ".el-radio-button",

        # 复选框
        "checkbox": ".el-checkbox",
        "checkbox_group": ".el-checkbox-group",
        "checkbox_button": ".el-checkbox-button",

        # 级联选择器
        "cascader": ".el-cascader",
        "cascader_panel": ".el-cascader-panel",
        "cascader_node": ".el-cascader-node",

        # 表格
        "table": ".el-table",
        "table_header": ".el-table__header",
        "table_body": ".el-table__body",
        "table_row": ".el-table__row",
        "table_cell": ".el-table__cell",

        # 弹窗
        "dialog": ".el-dialog",
        "dialog_header": ".el-dialog__header",
        "dialog_title": ".el-dialog__title",
        "dialog_body": ".el-dialog__body",
        "dialog_footer": ".el-dialog__footer",
        "dialog_close": ".el-dialog__headerbtn",

        # 抽屉
        "drawer": ".el-drawer",
        "drawer_header": ".el-drawer__header",
        "drawer_title": ".el-drawer__title",
        "drawer_body": ".el-drawer__body",
        "drawer_footer": ".el-drawer__footer",
        "drawer_close": ".el-drawer__close-btn",

        # 消息提示
        "message": ".el-message",
        "notification": ".el-notification",
        "message_box": ".el-message-box",

        # 按钮
        "button": ".el-button",
        "button_primary": ".el-button--primary",
        "button_success": ".el-button--success",
        "button_warning": ".el-button--warning",
        "button_danger": ".el-button--danger",
        "button_info": ".el-button--info",

        # 菜单
        "menu": ".el-menu",
        "menu_item": ".el-menu-item",
        "submenu": ".el-submenu",
    }

    # VXE Table 组件选择器
    VXE_TABLE = {
        "table": ".vxe-table",
        "table_header": ".vxe-table--header",
        "table_body": ".vxe-table--body",
        "table_row": ".vxe-body--row",
        "table_cell": ".vxe-cell",
        "checkbox": ".vxe-cell--checkbox",
        "radio": ".vxe-cell--radio",
    }

    # 通用选择器
    COMMON = {
        "container": ".container, .app-main, .main-container",
        "toolbar": ".toolbar, .tool-bar, .operation",
        "pagination": ".el-pagination, .vxe-pager",
        "loading": ".el-loading-mask, .vxe-loading",
        "overlay": ".el-overlay, .vxe-modal--wrapper",
    }

    # 按钮文本映射
    BUTTON_TEXTS = {
        "create": ["新增", "添加", "创建", "新建", "Create", "Add"],
        "edit": ["编辑", "修改", "更新", "Edit", "Update"],
        "delete": ["删除", "移除", "作废", "Delete", "Remove"],
        "query": ["查询", "搜索", "筛选", "Query", "Search", "Filter"],
        "submit": ["提交", "保存", "确定", "确认", "Submit", "Save", "OK"],
        "cancel": ["取消", "关闭", "Cancel", "Close"],
        "export": ["导出", "下载", "Export", "Download"],
        "import": ["导入", "上传", "Import", "Upload"],
        "reset": ["重置", "清除", "Reset", "Clear"],
    }

    # 字段类型识别关键词
    FIELD_KEYWORDS = {
        "email": ["邮箱", "邮件", "email", "mail"],
        "phone": ["电话", "手机", "联系电话", "phone", "mobile", "tel"],
        "name": ["名称", "姓名", "名字", "name", "姓名"],
        "code": ["编码", "编号", "代码", "code", "no", "id"],
        "amount": ["金额", "价格", "费用", "单价", "amount", "price", "cost"],
        "date": ["日期", "时间", "date", "time", "日期时间"],
        "address": ["地址", "住址", "address", "location"],
        "quantity": ["数量", "个数", "quantity", "qty", "count"],
        "remark": ["备注", "描述", "说明", "remark", "description"],
    }

    # 等待超时配置（毫秒）
    TIMEOUTS = {
        "element": 5000,
        "page_load": 30000,
        "ajax": 10000,
        "animation": 1000,
        "dialog": 5000,
        "dropdown": 3000,
    }

    # 重试配置
    RETRY = {
        "max_attempts": 3,
        "delay": 500,
        "backoff": 1.5,
    }


element_config = ElementConfig()