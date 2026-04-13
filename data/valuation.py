"""模块三：估值分析

使用百度股市通获取历史PE/PB序列计算百分位，
realtime数据（已在fetcher中提前获取）作为兜底。
"""

import traceback
import akshare as ak
import pandas as pd


def fetch_valuation(symbol: str, realtime: dict | None = None) -> dict:
    """获取个股估值数据（PE/PB历史百分位等）。

    优先从百度股市通获取历史PE/PB序列来计算百分位。
    如果百度接口失败，则用 realtime 数据中的当前PE/PB兜底。

    Args:
        symbol: 6位股票代码
        realtime: 实时行情字典（含 市盈率/市净率/股息率 等），可选

    Returns:
        估值数据字典
    """
    result = {}
    errors = []

    pe_ttm, pb, dividend = 0.0, 0.0, 0.0
    pe_pct_str, pb_pct_str = "数据不足", "数据不足"

    if realtime:
        pe_ttm = _safe_float(realtime.get("市盈率", 0))
        pb = _safe_float(realtime.get("市净率", 0))
        dividend = _safe_float(realtime.get("股息率", 0))
        result["总市值"] = _safe_float(realtime.get("总市值", 0))

    try:
        pe_df = ak.stock_zh_valuation_baidu(
            symbol=symbol, indicator="市盈率(TTM)", period="近十年"
        )
        if pe_df is not None and not pe_df.empty:
            pe_series = pd.to_numeric(pe_df.iloc[:, 1], errors="coerce").dropna()
            if pe_ttm == 0 and not pe_series.empty:
                pe_ttm = round(float(pe_series.iloc[-1]), 4)
            pe_pct_str = _calc_percentile(pe_series, pe_ttm)
    except Exception as e:
        errors.append(f"百度PE接口: {e}")
        traceback.print_exc()

    try:
        pb_df = ak.stock_zh_valuation_baidu(
            symbol=symbol, indicator="市净率", period="近十年"
        )
        if pb_df is not None and not pb_df.empty:
            pb_series = pd.to_numeric(pb_df.iloc[:, 1], errors="coerce").dropna()
            if pb == 0 and not pb_series.empty:
                pb = round(float(pb_series.iloc[-1]), 4)
            pb_pct_str = _calc_percentile(pb_series, pb)
    except Exception as e:
        errors.append(f"百度PB接口: {e}")
        traceback.print_exc()

    result["PE_TTM"] = pe_ttm
    result["PE百分位"] = pe_pct_str
    result["PB"] = pb
    result["PB百分位"] = pb_pct_str
    result["股息率_TTM"] = dividend
    result["估值评级"] = _valuation_rating(pe_pct_str, pb_pct_str)

    if errors:
        result["错误"] = "; ".join(errors)
        if pe_ttm > 0 or pb > 0:
            result["数据来源"] = "realtime兜底(仅当前值,无历史百分位)"

    return result


def _calc_percentile(series: pd.Series, current_value: float) -> str:
    if series.empty or current_value == 0:
        return "数据不足"
    pct = round((series < current_value).sum() / len(series) * 100, 1)
    return f"{pct}%"


def _valuation_rating(pe_pct: str, pb_pct: str) -> str:
    try:
        pe_val = float(pe_pct.replace("%", ""))
        pb_val = float(pb_pct.replace("%", ""))
    except (ValueError, AttributeError):
        return "无法判断"

    avg = (pe_val + pb_val) / 2

    if avg <= 20:
        return "严重低估"
    elif avg <= 35:
        return "低估"
    elif avg <= 65:
        return "合理"
    elif avg <= 80:
        return "高估"
    else:
        return "严重高估"


def _safe_float(val, default=0):
    try:
        if val is None or val == "" or (isinstance(val, float) and pd.isna(val)):
            return default
        return round(float(val), 4)
    except (ValueError, TypeError):
        return default
