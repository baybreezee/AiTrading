"""通用工具函数"""

import time
import random
import functools
from datetime import datetime


def retry(max_retries: int = 2, base_delay: float = 1.0, jitter: float = 1.0):
    """通用重试装饰器，带随机延迟。"""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exc = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exc = e
                    if attempt < max_retries:
                        delay = base_delay + random.uniform(0, jitter)
                        time.sleep(delay)
            raise last_exc
        return wrapper
    return decorator


def request_pause(min_sec: float = 0.5, max_sec: float = 1.5):
    """模块间随机暂停，降低被限流概率。"""
    time.sleep(random.uniform(min_sec, max_sec))


def is_trading_hours() -> bool:
    """粗略判断当前是否在 A 股交易时段（含集合竞价）。"""
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    t = now.hour * 100 + now.minute
    return (915 <= t <= 1130) or (1300 <= t <= 1500)


def format_large_number(num) -> str:
    """将大数字格式化为可读形式（亿/万）。"""
    try:
        num = float(num)
    except (ValueError, TypeError):
        return str(num)

    abs_num = abs(num)
    sign = "-" if num < 0 else ""

    if abs_num >= 1e8:
        return f"{sign}{abs_num / 1e8:.2f}亿"
    elif abs_num >= 1e4:
        return f"{sign}{abs_num / 1e4:.2f}万"
    else:
        return f"{sign}{abs_num:.2f}"


def validate_symbol(symbol: str) -> str:
    """校验并标准化股票代码。

    Args:
        symbol: 用户输入的股票代码

    Returns:
        标准化后的6位股票代码

    Raises:
        ValueError: 股票代码格式不正确
    """
    symbol = symbol.strip()

    for prefix in ["sh", "sz", "SH", "SZ"]:
        if symbol.startswith(prefix):
            symbol = symbol[len(prefix):]

    if symbol.startswith("sh.") or symbol.startswith("sz."):
        symbol = symbol[3:]

    symbol = symbol.lstrip("0") if len(symbol) > 6 else symbol
    symbol = symbol.zfill(6)

    if not symbol.isdigit() or len(symbol) != 6:
        raise ValueError(f"无效的股票代码: {symbol}")

    return symbol


def get_market_by_symbol(symbol: str) -> str:
    """根据股票代码判断所属市场。"""
    if symbol.startswith(("60", "68")):
        return "sh"
    elif symbol.startswith(("00", "30")):
        return "sz"
    elif symbol.startswith("83") or symbol.startswith("43"):
        return "bj"
    else:
        return "unknown"


def to_xq_symbol(symbol: str) -> str:
    """东财6位代码 → 雪球格式（如 600519 → SH600519）。"""
    market = get_market_by_symbol(symbol)
    prefix_map = {"sh": "SH", "sz": "SZ", "bj": "BJ"}
    return f"{prefix_map.get(market, 'SH')}{symbol}"


def to_em_symbol(symbol: str) -> str:
    """雪球格式 → 东财6位代码（如 SH600519 → 600519）。"""
    for prefix in ["SH", "SZ", "BJ", "sh", "sz", "bj"]:
        if symbol.startswith(prefix):
            return symbol[len(prefix):]
    return symbol
