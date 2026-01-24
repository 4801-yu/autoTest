# utils/paths.py
from __future__ import annotations

from pathlib import Path
import hashlib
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


def sanitize_filename(name: str, replacement: str = "_", max_length: int | None = None) -> str:
    """
    清理文件名，兼容 Windows 非法字符。
    """
    if not name:
        return "unnamed"
    safe = re.sub(r'[<>:"/\\\\|?*]+', replacement, name)
    safe = safe.strip().strip(".")
    if max_length and len(safe) > max_length:
        digest = hashlib.sha1(safe.encode("utf-8")).hexdigest()[:8]
        keep = max(1, max_length - len(digest) - 1)
        safe = f"{safe[:keep]}_{digest}"
    return safe or "unnamed"
