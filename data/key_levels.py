"""模块五：关键价位计算"""

import pandas as pd
import numpy as np


def calculate_key_levels(df: pd.DataFrame, current_price: float) -> dict:
    """计算支撑位、压力位和关键价位。

    基于多种方法综合计算：
    - 近期高低点
    - 布林带轨道
    - 整数关口
    - 均线位置

    Args:
        df: K线数据 DataFrame
        current_price: 当前价格

    Returns:
        关键价位字典
    """
    if current_price <= 0:
        return {
            "支撑位": [], "压力位": [],
            "距最近支撑": "无", "距最近压力": "无",
            "近期缺口": [], "错误": "当前价格为0，无法计算",
        }

    supports = []
    resistances = []

    recent_20 = df.tail(20)
    recent_60 = df.tail(60) if len(df) >= 60 else df

    recent_low_20 = recent_20["low"].min()
    recent_high_20 = recent_20["high"].max()
    recent_low_60 = recent_60["low"].min()
    recent_high_60 = recent_60["high"].max()

    if recent_low_20 < current_price:
        supports.append(("近20日最低", round(recent_low_20, 2)))
    if recent_low_60 < current_price:
        supports.append(("近60日最低", round(recent_low_60, 2)))
    if recent_high_20 > current_price:
        resistances.append(("近20日最高", round(recent_high_20, 2)))
    if recent_high_60 > current_price:
        resistances.append(("近60日最高", round(recent_high_60, 2)))

    close = df["close"]
    for period, label in [(20, "MA20"), (60, "MA60")]:
        if len(close) >= period:
            ma_val = round(close.rolling(period).mean().iloc[-1], 2)
            if ma_val < current_price:
                supports.append((label, ma_val))
            elif ma_val > current_price:
                resistances.append((label, ma_val))

    step = _get_round_step(current_price)
    round_below = int(current_price / step) * step
    round_above = round_below + step
    if round_below < current_price:
        supports.append(("整数关口", round(round_below, 2)))
    if round_above > current_price:
        resistances.append(("整数关口", round(round_above, 2)))

    supports.sort(key=lambda x: x[1], reverse=True)
    resistances.sort(key=lambda x: x[1])

    supports = supports[:3]
    resistances = resistances[:3]

    gaps = _find_gaps(df)

    dist_support = (
        round((current_price - supports[0][1]) / current_price * 100, 2)
        if supports
        else None
    )
    dist_resistance = (
        round((resistances[0][1] - current_price) / current_price * 100, 2)
        if resistances
        else None
    )

    return {
        "支撑位": [{"类型": s[0], "价格": s[1]} for s in supports],
        "压力位": [{"类型": r[0], "价格": r[1]} for r in resistances],
        "距最近支撑": f"{dist_support}%" if dist_support is not None else "无",
        "距最近压力": f"{dist_resistance}%" if dist_resistance is not None else "无",
        "近期缺口": gaps,
    }


def _get_round_step(price: float) -> float:
    if price >= 100:
        return 10
    elif price >= 10:
        return 5
    elif price >= 5:
        return 1
    else:
        return 0.5


def _find_gaps(df: pd.DataFrame, lookback: int = 20) -> list:
    """查找近期跳空缺口。"""
    gaps = []
    recent = df.tail(lookback)

    for i in range(1, len(recent)):
        prev = recent.iloc[i - 1]
        curr = recent.iloc[i]

        if curr["low"] > prev["high"]:
            gaps.append({
                "类型": "向上跳空",
                "缺口区间": f"{round(prev['high'], 2)} - {round(curr['low'], 2)}",
                "日期": str(curr.get("date", "")),
            })
        elif curr["high"] < prev["low"]:
            gaps.append({
                "类型": "向下跳空",
                "缺口区间": f"{round(curr['high'], 2)} - {round(prev['low'], 2)}",
                "日期": str(curr.get("date", "")),
            })

    return gaps if gaps else [{"类型": "无缺口", "缺口区间": "无", "日期": "无"}]
