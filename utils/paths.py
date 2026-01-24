# utils/paths.py
from __future__ import annotations

from pathlib import Path
import re

# 项目根目录（以 config/ 的上一级为根）
BASE_DIR = Path(__file__).resolve().parent.parent

# 统一口径目录
RESOURCES_DIR = BASE_DIR / "resources"
OUTPUT_DIR = BASE_DIR / "output"

# output 子目录
LOGS_DIR = OUTPUT_DIR / "logs"
SCREENSHOTS_DIR = OUTPUT_DIR / "screenshots"
RESULTS_DIR = OUTPUT_DIR / "results"
EXPORTS_DIR = OUTPUT_DIR / "exports"

# resources 子目录
CASES_DIR = RESOURCES_DIR / "cases"
TREES_DIR = RESOURCES_DIR / "trees"
PAGES_DIR = RESOURCES_DIR / "pages"
FIXTURES_DIR = RESOURCES_DIR / "fixtures"
STORAGE_DIR = RESOURCES_DIR / "storage"


def ensure_dirs() -> None:
    """
    在运行期确保目录存在（避免 FileNotFoundError / 权限混乱）
    """
    dirs = [
        RESOURCES_DIR,
        OUTPUT_DIR,
        LOGS_DIR,
        SCREENSHOTS_DIR,
        RESULTS_DIR,
        EXPORTS_DIR,
        CASES_DIR,
        TREES_DIR,
        PAGES_DIR,
        FIXTURES_DIR,
        STORAGE_DIR,
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)


def sanitize_filename(
    name: str,
    replacement: str = "_",
    max_len: int = 120,
    *,
    max_length: int | None = None,
) -> str:
    """
    清理文件名（保留中文），兼容 Windows 非法字符并限制长度。
    """
    if max_length is not None:
        max_len = max_length
    max_len = max(1, int(max_len or 120))

    if not name:
        return "unnamed"

    text = str(name)
    rep = replacement or "_"
    # 控制字符 -> replacement
    text = re.sub(r"[\x00-\x1f\x7f]+", rep, text)
    # Windows 非法字符 -> replacement
    text = re.sub(r'[<>:"/\\\\|?*]+', rep, text)
    # 折叠空白与常见分隔符，保留中文
    text = re.sub(r"\s+", rep, text)
    text = re.sub(rf"{re.escape(rep)}+", rep, text)
    text = re.sub(rf"[{re.escape(rep)}\\-]{{2,}}", rep, text)
    text = text.strip(f" ._-{rep}")

    if len(text) > max_len:
        text = text[:max_len].rstrip(" ._-")

    return text or "unnamed"


def decode_u_escapes(s: str) -> str:
    """
    将形如 _uXXXX 的序列反解码为对应 Unicode 字符。
    """
    if not s:
        return ""

    def _replace(match: re.Match[str]) -> str:
        try:
            return chr(int(match.group(1), 16))
        except Exception:
            return match.group(0)

    return re.sub(r"_u([0-9a-fA-F]{4})", _replace, str(s))
