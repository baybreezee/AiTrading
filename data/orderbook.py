"""模块二：盘口数据（东财单股接口）"""

import traceback
import akshare as ak
import pandas as pd

from utils.helpers import retry


def fetch_orderbook(symbol: str) -> dict:
    """获取买卖五档盘口数据。

    使用东财单股接口 stock_bid_ask_em，秒级响应。
    非交易时段可能返回空数据，此时返回占位结构而非抛异常。

    Args:
        symbol: 6位股票代码

    Returns:
        盘口数据字典
    """
    df = _get_bid_ask_with_retry(symbol)

    if df is None or df.empty:
        return _empty_orderbook("盘口数据为空（可能为非交易时段）")

    data = dict(zip(df["item"], df["value"]))

    bids = []
    asks = []
    cn_nums = ["一", "二", "三", "四", "五"]

    for i, cn in enumerate(cn_nums):
        bid_price = _safe_float(data.get(f"买{cn}价", 0))
        bid_vol = _safe_float(data.get(f"买{cn}量", 0))
        bids.append({"价格": bid_price, "数量": bid_vol})

        ask_price = _safe_float(data.get(f"卖{cn}价", 0))
        ask_vol = _safe_float(data.get(f"卖{cn}量", 0))
        asks.append({"价格": ask_price, "数量": ask_vol})

    total_bid = sum(b["数量"] for b in bids)
    total_ask = sum(a["数量"] for a in asks)
    bid_ask_ratio = round(total_bid / total_ask, 2) if total_ask > 0 else 0
    wei_bi = (
        round((total_bid - total_ask) / (total_bid + total_ask) * 100, 2)
        if (total_bid + total_ask) > 0
        else 0
    )

    return {
        "买盘五档": bids,
        "卖盘五档": asks,
        "买盘总量": total_bid,
        "卖盘总量": total_ask,
        "买卖比": bid_ask_ratio,
        "委比": wei_bi,
        "最新价": _safe_float(data.get("最新", 0)),
        "涨跌幅": _safe_float(data.get("涨跌幅", 0)),
    }


@retry(max_retries=1, base_delay=1.0, jitter=1.0)
def _get_bid_ask_with_retry(symbol: str):
    return ak.stock_bid_ask_em(symbol=symbol)


def _empty_orderbook(reason: str = "") -> dict:
    empty_five = [{"价格": 0, "数量": 0}] * 5
    return {
        "买盘五档": empty_five,
        "卖盘五档": empty_five,
        "买盘总量": 0, "卖盘总量": 0,
        "买卖比": 0, "委比": 0,
        "最新价": 0, "涨跌幅": 0,
        "提示": reason,
    }


def _safe_float(val, default=0):
    try:
        if val is None or val == "":
            return default
        return round(float(val), 2)
    except (ValueError, TypeError):
        return default
