"""模块七：止损止盈计算

基于 ATR、百分比、支撑压力位、均线等多种方法综合计算。
纯本地计算，零 API 调用。
"""

import pandas as pd
import ta


def calculate_stop_levels(
    df: pd.DataFrame,
    current_price: float,
    supports: list = None,
    resistances: list = None,
) -> dict:
    """计算止损止盈建议。

    Args:
        df: K线 DataFrame
        current_price: 当前价格
        supports: 支撑位列表 [{"类型": ..., "价格": ...}, ...]
        resistances: 压力位列表

    Returns:
        止损止盈建议字典
    """
    if df.empty or current_price <= 0:
        return {"错误": "数据不足，无法计算"}

    close = df["close"]
    high = df["high"]
    low = df["low"]

    atr_val = ta.volatility.AverageTrueRange(
        high, low, close, window=14
    ).average_true_range().iloc[-1]

    # --- 止损计算 ---
    sl_atr_aggressive = round(current_price - 1.5 * atr_val, 2)
    sl_atr_normal = round(current_price - 2 * atr_val, 2)
    sl_pct = round(current_price * 0.95, 2)

    sl_support = None
    if supports:
        nearest = supports[0].get("价格", 0) if supports else 0
        if nearest > 0:
            sl_support = round(nearest * 0.98, 2)

    ma20 = close.rolling(20).mean().iloc[-1]
    sl_ma20 = round(ma20 * 0.99, 2) if ma20 < current_price else None

    # --- 止盈计算 ---
    tp_atr = round(current_price + 3 * atr_val, 2)
    tp_pct = round(current_price * 1.10, 2)

    tp_resistance = None
    if resistances:
        nearest_r = resistances[0].get("价格", 0) if resistances else 0
        if nearest_r > 0:
            tp_resistance = round(nearest_r, 2)

    ma60 = close.rolling(60).mean().iloc[-1] if len(close) >= 60 else None
    tp_ma60 = round(ma60, 2) if ma60 and ma60 > current_price else None

    # --- 推荐止损/止盈 ---
    stop_loss_candidates = [v for v in [sl_atr_normal, sl_pct, sl_support, sl_ma20] if v and v > 0]
    take_profit_candidates = [v for v in [tp_atr, tp_pct, tp_resistance, tp_ma60] if v and v > 0]

    suggested_sl = round(max(stop_loss_candidates), 2) if stop_loss_candidates else sl_pct
    suggested_tp_1 = round(min(take_profit_candidates), 2) if take_profit_candidates else tp_pct
    suggested_tp_2 = tp_atr

    sl_distance = current_price - suggested_sl
    tp_distance = suggested_tp_1 - current_price
    risk_reward = round(tp_distance / sl_distance, 2) if sl_distance > 0 else 0

    return {
        "止损": {
            "ATR法(激进)": sl_atr_aggressive,
            "ATR法(稳健)": sl_atr_normal,
            "百分比法(5%)": sl_pct,
            "支撑位法": sl_support or "无支撑参考",
            "MA20法": sl_ma20 or "MA20在价格上方",
            "建议止损": suggested_sl,
        },
        "止盈": {
            "ATR法(3倍)": tp_atr,
            "百分比法(10%)": tp_pct,
            "压力位法": tp_resistance or "无压力参考",
            "MA60法": tp_ma60 or "MA60在价格下方",
            "第一目标": suggested_tp_1,
            "第二目标": suggested_tp_2,
        },
        "盈亏比": risk_reward,
        "ATR14": round(atr_val, 2),
        "当前价": current_price,
    }
