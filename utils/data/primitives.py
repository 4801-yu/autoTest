
from __future__ import annotations

import random
import re
import secrets
import string
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, Mapping, Optional, Tuple


@dataclass(frozen=True)
class RandomContext:
    """
    原子造数能力（唯一入口的底层能力）。

    说明：
    - 默认不做 seed（保证用例之间更不易碰撞）
    - 如需可复现，可自行在上层注入 random.Random(seed)
    """

    rng: random.Random = random.Random()

    def random_string(self, length: int) -> str:
        chars = string.ascii_letters + string.digits
        return "".join(self.rng.choice(chars) for _ in range(max(0, int(length))))

    def random_int(self, min_val: int, max_val: int) -> int:
        a, b = int(min_val), int(max_val)
        if a > b:
            a, b = b, a
        return self.rng.randint(a, b)

    def random_float(self, min_val: float, max_val: float, decimals: int = 2) -> float:
        a, b = float(min_val), float(max_val)
        if a > b:
            a, b = b, a
        val = self.rng.uniform(a, b)
        return round(val, max(0, int(decimals)))

    def date_str(self, fmt: str, days_offset: int = 0) -> str:
        return (datetime.now() + timedelta(days=int(days_offset))).strftime(fmt)

    def datetime_str(self, fmt: str, days_offset: int = 0) -> str:
        return (datetime.now() + timedelta(days=int(days_offset))).strftime(fmt)

    def unique_suffix(self, length: int = 10) -> str:
        """
        高并发安全的唯一后缀：时间 + token。
        length 控制最终字符串长度（尽量短但碰撞概率极低）。
        """
        # token_hex(8) => 16 chars
        token = secrets.token_hex(8)
        ts = datetime.now().strftime("%H%M%S%f")  # 12~? chars
        raw = f"{ts}{token}"
        return raw[-max(6, int(length)) :]


_DEFAULT_CTX = RandomContext()


_TEMPLATE_CALL_RE = re.compile(r"\{([a-zA-Z_]\w*)(?::([^}]+))?\}")
_FUNC_CALL_RE = re.compile(r"^([a-zA-Z_]\w*)\((.*)\)$")


def _parse_args(arg_str: str) -> Tuple[Any, ...]:
    """
    解析模板函数参数：
    - 支持 int/float/str（用引号包裹）
    - 参数分隔用逗号
    """
    arg_str = (arg_str or "").strip()
    if not arg_str:
        return tuple()
    parts = [p.strip() for p in arg_str.split(",")]
    out = []
    for p in parts:
        if p == "":
            continue
        if (p.startswith("'") and p.endswith("'")) or (p.startswith('"') and p.endswith('"')):
            out.append(p[1:-1])
            continue
        # int/float
        try:
            if "." in p:
                out.append(float(p))
            else:
                out.append(int(p))
            continue
        except Exception:
            out.append(p)
    return tuple(out)


def render_template(value: Any, ctx: RandomContext = _DEFAULT_CTX, *, date_fmt: str, datetime_fmt: str) -> Any:
    """
    渲染字符串模板：
    - 支持 {random_string(6)} / {random_int(1,9)} / {random_float(1,10,2)}
    - 支持 {date:%Y-%m-%d} / {datetime:%Y%m%d%H%M%S}
    - 非 str 原样返回
    """
    if not isinstance(value, str):
        return value

    def repl(m: re.Match) -> str:
        inner = (m.group(1) or "").strip()
        fmt = m.group(2)

        # date/datetime 特殊形式：{date:%Y-%m-%d}
        if inner == "date":
            return ctx.date_str(fmt or date_fmt, 0)
        if inner == "datetime":
            return ctx.datetime_str(fmt or datetime_fmt, 0)

        # 函数形式：{random_string(6)}
        mm = _FUNC_CALL_RE.match(inner)
        if not mm:
            return m.group(0)

        fn = mm.group(1)
        args = _parse_args(mm.group(2))

        if fn == "random_string":
            return ctx.random_string(int(args[0]) if args else 8)
        if fn == "random_int":
            if len(args) >= 2:
                return str(ctx.random_int(int(args[0]), int(args[1])))
            return str(ctx.random_int(1, 1000))
        if fn == "random_float":
            # random_float(min,max,decimals)
            if len(args) >= 3:
                return str(ctx.random_float(float(args[0]), float(args[1]), int(args[2])))
            if len(args) >= 2:
                return str(ctx.random_float(float(args[0]), float(args[1]), 2))
            return str(ctx.random_float(0.01, 1000.0, 2))

        return m.group(0)

    # 允许同一字符串多个占位符
    return _TEMPLATE_CALL_RE.sub(repl, value)
