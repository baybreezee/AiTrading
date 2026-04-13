"""模块一：实时行情数据（多源：雪球 → 东财 → K线兜底）"""

import traceback
import akshare as ak
import pandas as pd

from utils.helpers import to_xq_symbol


def fetch_realtime_quote(symbol: str) -> dict:
    """获取单只股票的实时行情数据。

    多源策略：雪球 → 东财 stock_individual_info_em → K线最新日兜底。

    Args:
        symbol: 6位股票代码，如 "600519"

    Returns:
        包含实时行情各字段的字典
    """
    # ---- 源1: 雪球单股接口 ----
    try:
        data = _fetch_from_xueqiu(symbol)
        if data and data.get("最新价", 0) > 0:
            data["_数据源"] = "雪球"
            return data
    except Exception as e:
        print(f"[实时行情] 雪球接口失败: {e}")

    # ---- 源2: 东财 stock_individual_info_em + stock_bid_ask_em ----
    try:
        data = _fetch_from_em(symbol)
        if data and data.get("最新价", 0) > 0:
            data["_数据源"] = "东财"
            return data
    except Exception as e:
        print(f"[实时行情] 东财接口失败: {e}")

    # ---- 源3: K线最后一天收盘价兜底 ----
    try:
        data = _fetch_from_kline_last(symbol)
        if data and data.get("最新价", 0) > 0:
            data["_数据源"] = "K线兜底"
            return data
    except Exception as e:
        print(f"[实时行情] K线兜底失败: {e}")

    raise ValueError(f"所有数据源均失败，无法获取 {symbol} 实时行情")


def _fetch_from_xueqiu(symbol: str) -> dict:
    """从雪球获取实时行情。"""
    xq_symbol = to_xq_symbol(symbol)
    df = ak.stock_individual_spot_xq(symbol=xq_symbol)
    if df is None or df.empty:
        return {}
    data = dict(zip(df["item"], df["value"]))
    return {
        "名称": data.get("名称", data.get("代码", "")),
        "代码": symbol,
        "最新价": _safe_float(data.get("现价", data.get("current", 0))),
        "涨跌幅": _safe_float(data.get("涨幅", data.get("percent", 0))),
        "涨跌额": _safe_float(data.get("涨跌", data.get("chg", 0))),
        "成交额": _safe_float(data.get("成交额", data.get("amount", 0))),
        "振幅": _safe_float(data.get("振幅", data.get("amplitude", 0))),
        "今日最高": _safe_float(data.get("最高", data.get("high", 0))),
        "今日最低": _safe_float(data.get("最低", data.get("low", 0))),
        "今日开盘": _safe_float(data.get("今开", data.get("open", 0))),
        "昨日收盘": _safe_float(data.get("昨收", data.get("last_close", 0))),
        "换手率": _safe_float(data.get("换手率", data.get("turnover_rate", 0))),
        "市盈率": _safe_float(data.get("市盈率(TTM)", data.get("pe_ttm", 0))),
        "市净率": _safe_float(data.get("市净率", data.get("pb", 0))),
        "总市值": _safe_float(data.get("总市值", data.get("market_capital", 0))),
        "流通市值": _safe_float(data.get("流通市值", data.get("float_market_capital", 0))),
        "52周最高": _safe_float(data.get("52周最高", data.get("high52w", 0))),
        "52周最低": _safe_float(data.get("52周最低", data.get("low52w", 0))),
        "均价": _safe_float(data.get("均价", data.get("avg_price", 0))),
        "股息率": _safe_float(data.get("股息率(TTM)", data.get("dividend_yield", 0))),
    }


def _fetch_from_em(symbol: str) -> dict:
    """从东财合并获取实时行情（info + bid_ask）。"""
    result = {"代码": symbol}

    # stock_individual_info_em 拿到基本字段
    info_df = ak.stock_individual_info_em(symbol=symbol)
    if info_df is not None and not info_df.empty:
        info = dict(zip(info_df["item"], info_df["value"]))
        result["名称"] = str(info.get("股票简称", ""))
        result["总市值"] = _safe_float(info.get("总市值", 0))
        result["流通市值"] = _safe_float(info.get("流通市值", 0))
        result["市盈率"] = _safe_float(info.get("市盈率(动态)", 0))
        result["市净率"] = _safe_float(info.get("市净率", 0))

    # stock_bid_ask_em 拿到最新价和盘口信息
    bid_df = ak.stock_bid_ask_em(symbol=symbol)
    if bid_df is not None and not bid_df.empty:
        bid = dict(zip(bid_df["item"], bid_df["value"]))
        result["最新价"] = _safe_float(bid.get("最新", 0))
        result["涨跌幅"] = _safe_float(bid.get("涨跌幅", 0))
        result["涨跌额"] = _safe_float(bid.get("涨跌额", 0))
        result["今日最高"] = _safe_float(bid.get("最高", 0))
        result["今日最低"] = _safe_float(bid.get("最低", 0))
        result["今日开盘"] = _safe_float(bid.get("今开", 0))
        result["昨日收盘"] = _safe_float(bid.get("昨收", 0))

    # 补充未覆盖的字段为默认值
    for key in ["成交额", "振幅", "换手率", "52周最高", "52周最低", "均价", "股息率"]:
        result.setdefault(key, 0)
    result.setdefault("名称", "")
    result.setdefault("最新价", 0)

    return result


def _fetch_from_kline_last(symbol: str) -> dict:
    """从K线最后一天数据兜底，只能拿到价格相关字段。"""
    df = ak.stock_zh_a_hist(symbol=symbol, period="daily", adjust="qfq")
    if df is None or df.empty:
        return {}
    last = df.iloc[-1]
    return {
        "名称": "",
        "代码": symbol,
        "最新价": _safe_float(last.get("收盘", 0)),
        "涨跌幅": _safe_float(last.get("涨跌幅", 0)),
        "涨跌额": _safe_float(last.get("涨跌额", 0)),
        "成交额": _safe_float(last.get("成交额", 0)),
        "振幅": _safe_float(last.get("振幅", 0)),
        "今日最高": _safe_float(last.get("最高", 0)),
        "今日最低": _safe_float(last.get("最低", 0)),
        "今日开盘": _safe_float(last.get("开盘", 0)),
        "昨日收盘": 0,
        "换手率": _safe_float(last.get("换手率", 0)),
        "市盈率": 0,
        "市净率": 0,
        "总市值": 0,
        "流通市值": 0,
        "52周最高": 0,
        "52周最低": 0,
        "均价": 0,
        "股息率": 0,
    }


def fetch_kline(symbol: str, period: str = "daily", days: int = 120) -> pd.DataFrame:
    """获取K线历史数据（东财单股接口，直接返回单只股票数据）。"""
    df = ak.stock_zh_a_hist(
        symbol=symbol,
        period=period,
        adjust="qfq",
    )

    df = df.tail(days).reset_index(drop=True)

    df.rename(
        columns={
            "日期": "date",
            "开盘": "open",
            "收盘": "close",
            "最高": "high",
            "最低": "low",
            "成交量": "volume",
            "成交额": "amount",
        },
        inplace=True,
    )

    for col in ["open", "close", "high", "low", "volume", "amount"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def _safe_float(val, default=0):
    try:
        if val is None or val == "" or (isinstance(val, float) and pd.isna(val)):
            return default
        return round(float(val), 4)
    except (ValueError, TypeError):
        return default
