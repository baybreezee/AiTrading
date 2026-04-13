"""模块三：技术指标计算（丰富版）"""

import pandas as pd
import numpy as np
import ta


def calculate_all_indicators(df: pd.DataFrame) -> dict:
    """计算全部技术指标。

    Args:
        df: K线 DataFrame，需包含 open/close/high/low/volume 列

    Returns:
        各类指标的字典
    """
    result = {}
    result["趋势指标"] = _trend_indicators(df)
    result["震荡指标"] = _oscillator_indicators(df)
    result["通道与波动"] = _channel_indicators(df)
    result["量能指标"] = _volume_indicators(df)
    result["K线形态"] = _kline_patterns(df)
    return result


def _trend_indicators(df: pd.DataFrame) -> dict:
    """趋势类指标：MA / EMA / MACD / 均线排列"""
    close = df["close"]

    ma5 = close.rolling(5).mean().iloc[-1]
    ma10 = close.rolling(10).mean().iloc[-1]
    ma20 = close.rolling(20).mean().iloc[-1]
    ma60 = close.rolling(60).mean().iloc[-1] if len(df) >= 60 else None
    ma120 = close.rolling(120).mean().iloc[-1] if len(df) >= 120 else None

    macd_obj = ta.trend.MACD(close, window_slow=26, window_fast=12, window_sign=9)
    dif = macd_obj.macd().iloc[-1]
    dea = macd_obj.macd_signal().iloc[-1]
    macd_hist = macd_obj.macd_diff().iloc[-1]

    prev_dif = macd_obj.macd().iloc[-2]
    prev_dea = macd_obj.macd_signal().iloc[-2]

    if prev_dif <= prev_dea and dif > dea:
        macd_status = "金叉"
    elif prev_dif >= prev_dea and dif < dea:
        macd_status = "死叉"
    elif dif > dea:
        macd_status = "多头运行"
    else:
        macd_status = "空头运行"

    mas = [v for v in [ma5, ma10, ma20, ma60, ma120] if v is not None]
    if all(mas[i] >= mas[i + 1] for i in range(len(mas) - 1)):
        ma_alignment = "多头排列"
    elif all(mas[i] <= mas[i + 1] for i in range(len(mas) - 1)):
        ma_alignment = "空头排列"
    else:
        ma_alignment = "交缠"

    return {
        "MA5": round(ma5, 2),
        "MA10": round(ma10, 2),
        "MA20": round(ma20, 2),
        "MA60": round(ma60, 2) if ma60 else "数据不足",
        "MA120": round(ma120, 2) if ma120 else "数据不足",
        "MACD_DIF": round(dif, 4),
        "MACD_DEA": round(dea, 4),
        "MACD柱": round(macd_hist, 4),
        "MACD状态": macd_status,
        "均线排列": ma_alignment,
    }


def _oscillator_indicators(df: pd.DataFrame) -> dict:
    """震荡类指标：RSI / KDJ / WR / CCI"""
    close = df["close"]
    high = df["high"]
    low = df["low"]

    rsi6 = ta.momentum.RSIIndicator(close, window=6).rsi().iloc[-1]
    rsi14 = ta.momentum.RSIIndicator(close, window=14).rsi().iloc[-1]

    stoch = ta.momentum.StochasticOscillator(
        high, low, close, window=9, smooth_window=3
    )
    k_val = stoch.stoch().iloc[-1]
    d_val = stoch.stoch_signal().iloc[-1]
    j_val = 3 * k_val - 2 * d_val

    wr = ta.momentum.WilliamsRIndicator(high, low, close, lbp=14).williams_r().iloc[-1]
    cci = ta.trend.CCIIndicator(high, low, close, window=14).cci().iloc[-1]

    def _rsi_status(val):
        if val > 80:
            return "严重超买"
        elif val > 70:
            return "超买"
        elif val < 20:
            return "严重超卖"
        elif val < 30:
            return "超卖"
        return "中性"

    return {
        "RSI6": round(rsi6, 2),
        "RSI14": round(rsi14, 2),
        "RSI状态": _rsi_status(rsi14),
        "KDJ_K": round(k_val, 2),
        "KDJ_D": round(d_val, 2),
        "KDJ_J": round(j_val, 2),
        "WR14": round(wr, 2),
        "CCI14": round(cci, 2),
    }


def _channel_indicators(df: pd.DataFrame) -> dict:
    """通道/波动类指标：布林带 / ATR"""
    close = df["close"]
    high = df["high"]
    low = df["low"]

    boll = ta.volatility.BollingerBands(close, window=20, window_dev=2)
    upper = boll.bollinger_hband().iloc[-1]
    mid = boll.bollinger_mavg().iloc[-1]
    lower = boll.bollinger_lband().iloc[-1]
    width = round((upper - lower) / mid * 100, 2) if mid else 0

    atr = ta.volatility.AverageTrueRange(high, low, close, window=14).average_true_range().iloc[-1]

    current_price = close.iloc[-1]
    price_position = ""
    if current_price > upper:
        price_position = "突破上轨（超强）"
    elif current_price > mid:
        price_position = "中轨上方（偏强）"
    elif current_price > lower:
        price_position = "中轨下方（偏弱）"
    else:
        price_position = "跌破下轨（超弱）"

    return {
        "BOLL上轨": round(upper, 2),
        "BOLL中轨": round(mid, 2),
        "BOLL下轨": round(lower, 2),
        "BOLL带宽": width,
        "BOLL位置": price_position,
        "ATR14": round(atr, 2),
    }


def _volume_indicators(df: pd.DataFrame) -> dict:
    """量能类指标：成交量均线 / OBV / 量价关系"""
    close = df["close"]
    volume = df["volume"]

    vol_ma5 = volume.rolling(5).mean().iloc[-1]
    vol_ma10 = volume.rolling(10).mean().iloc[-1]
    current_vol = volume.iloc[-1]

    obv = ta.volume.OnBalanceVolumeIndicator(close, volume).on_balance_volume()
    obv_current = obv.iloc[-1]
    obv_prev = obv.iloc[-2]
    obv_trend = "上升" if obv_current > obv_prev else "下降"

    price_change = close.iloc[-1] - close.iloc[-2]
    vol_change = current_vol - volume.iloc[-2]

    if price_change > 0 and vol_change > 0:
        vol_price = "放量上涨（强势）"
    elif price_change > 0 and vol_change <= 0:
        vol_price = "缩量上涨（持续性存疑）"
    elif price_change < 0 and vol_change > 0:
        vol_price = "放量下跌（弱势）"
    elif price_change < 0 and vol_change <= 0:
        vol_price = "缩量下跌（恐慌减弱）"
    else:
        vol_price = "平盘"

    vol_ratio = round(current_vol / vol_ma5, 2) if vol_ma5 > 0 else 0

    return {
        "今日成交量": int(current_vol),
        "5日均量": int(vol_ma5),
        "10日均量": int(vol_ma10),
        "量比(vs5日)": vol_ratio,
        "OBV趋势": obv_trend,
        "量价关系": vol_price,
    }


def _kline_patterns(df: pd.DataFrame) -> dict:
    """近期K线形态识别（基于最后3根K线简单判断）"""
    patterns = []

    last = df.iloc[-1]
    body = abs(last["close"] - last["open"])
    upper_shadow = last["high"] - max(last["close"], last["open"])
    lower_shadow = min(last["close"], last["open"]) - last["low"]
    total_range = last["high"] - last["low"]

    if total_range == 0:
        patterns.append("一字板")
    elif body / total_range < 0.1:
        patterns.append("十字星（多空平衡）")
    elif lower_shadow > body * 2 and upper_shadow < body * 0.5:
        if last["close"] < last["open"]:
            patterns.append("锤子线（潜在见底信号）")
        else:
            patterns.append("锤子线（潜在见底信号）")
    elif upper_shadow > body * 2 and lower_shadow < body * 0.5:
        patterns.append("射击之星（潜在见顶信号）")

    prev = df.iloc[-2]
    if prev["close"] < prev["open"] and last["close"] > last["open"]:
        if last["close"] > prev["open"] and last["open"] < prev["close"]:
            patterns.append("看涨吞没形态")
    elif prev["close"] > prev["open"] and last["close"] < last["open"]:
        if last["close"] < prev["open"] and last["open"] > prev["close"]:
            patterns.append("看跌吞没形态")

    closes = df["close"].tail(20)
    if len(closes) >= 20:
        recent_high = closes.max()
        recent_low = closes.min()
        price_range = recent_high - recent_low
        if price_range > 0:
            later_range = closes.tail(5).max() - closes.tail(5).min()
            if later_range < price_range * 0.3:
                patterns.append("近期收敛整理")

    if not patterns:
        patterns.append("无明显特征形态")

    return {"识别形态": patterns}
