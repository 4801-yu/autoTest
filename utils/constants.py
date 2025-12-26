"""
常量定义模块
"""


class Constants:
    """常量类"""

    # 时间常量（毫秒）
    TIME = {
        "SECOND": 1000,
        "MINUTE": 60000,
        "HOUR": 3600000,
        "DAY": 86400000,
    }

    # 等待策略常量
    WAIT_STRATEGY = {
        "FIXED": "fixed",
        "EXPONENTIAL": "exponential",
        "FIBONACCI": "fibonacci",
        "POLLING": "polling",
    }

    # 浏览器常量
    BROWSER = {
        "CHROME": "chrome",
        "FIREFOX": "firefox",
        "WEBKIT": "webkit",
        "EDGE": "msedge",
    }

    # 设备常量
    DEVICE = {
        "DESKTOP": "desktop",
        "MOBILE": "mobile",
        "TABLET": "tablet",
    }

    # 测试状态常量
    TEST_STATUS = {
        "PASSED": "passed",
        "FAILED": "failed",
        "SKIPPED": "skipped",
        "ERROR": "error",
        "XFAIL": "xfail",
        "XPASS": "xpass",
    }

    # 元素状态常量
    ELEMENT_STATE = {
        "VISIBLE": "visible",
        "HIDDEN": "hidden",
        "ATTACHED": "attached",
        "DETACHED": "detached",
        "ENABLED": "enabled",
        "DISABLED": "disabled",
        "CHECKED": "checked",
        "UNCHECKED": "unchecked",
        "SELECTED": "selected",
        "UNSELECTED": "unselected",
    }

    # 按键常量
    KEY = {
        "ENTER": "Enter",
        "ESCAPE": "Escape",
        "TAB": "Tab",
        "BACKSPACE": "Backspace",
        "DELETE": "Delete",
        "SPACE": "Space",
        "ARROW_UP": "ArrowUp",
        "ARROW_DOWN": "ArrowDown",
        "ARROW_LEFT": "ArrowLeft",
        "ARROW_RIGHT": "ArrowRight",
        "HOME": "Home",
        "END": "End",
        "PAGE_UP": "PageUp",
        "PAGE_DOWN": "PageDown",
        "F1": "F1",
        "F2": "F2",
        "F3": "F3",
        "F4": "F4",
        "F5": "F5",
        "F6": "F6",
        "F7": "F7",
        "F8": "F8",
        "F9": "F9",
        "F10": "F10",
        "F11": "F11",
        "F12": "F12",
    }

    # 鼠标操作常量
    MOUSE = {
        "CLICK": "click",
        "DBLCLICK": "dblclick",
        "RIGHT_CLICK": "right_click",
        "HOVER": "hover",
        "DRAG_START": "drag_start",
        "DRAG_OVER": "drag_over",
        "DROP": "drop",
    }

    # 文件类型常量
    FILE_TYPE = {
        "IMAGE": ["png", "jpg", "jpeg", "gif", "bmp", "svg"],
        "DOCUMENT": ["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt"],
        "ARCHIVE": ["zip", "rar", "7z", "tar", "gz"],
        "AUDIO": ["mp3", "wav", "flac", "aac"],
        "VIDEO": ["mp4", "avi", "mov", "wmv", "flv"],
    }

    # HTTP 状态码常量
    HTTP_STATUS = {
        "OK": 200,
        "CREATED": 201,
        "ACCEPTED": 202,
        "NO_CONTENT": 204,
        "BAD_REQUEST": 400,
        "UNAUTHORIZED": 401,
        "FORBIDDEN": 403,
        "NOT_FOUND": 404,
        "METHOD_NOT_ALLOWED": 405,
        "CONFLICT": 409,
        "INTERNAL_SERVER_ERROR": 500,
        "BAD_GATEWAY": 502,
        "SERVICE_UNAVAILABLE": 503,
        "GATEWAY_TIMEOUT": 504,
    }

    # 数据库常量
    DATABASE = {
        "MYSQL": "mysql",
        "POSTGRESQL": "postgresql",
        "SQLITE": "sqlite",
        "ORACLE": "oracle",
        "SQLSERVER": "sqlserver",
        "MONGODB": "mongodb",
        "REDIS": "redis",
    }

    # 编码常量
    ENCODING = {
        "UTF8": "utf-8",
        "GBK": "gbk",
        "GB2312": "gb2312",
        "ISO8859": "iso-8859-1",
        "ASCII": "ascii",
    }

    # 操作系统常量
    OS = {
        "WINDOWS": "windows",
        "LINUX": "linux",
        "MACOS": "darwin",
        "ANDROID": "android",
        "IOS": "ios",
    }


constants = Constants()