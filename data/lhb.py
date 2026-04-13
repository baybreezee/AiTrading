"""模块八：龙虎榜数据"""

import traceback
import akshare as ak


def fetch_lhb(symbol: str) -> dict:
    """获取个股龙虎榜数据。

    先查询上榜日期，再获取最近一次上榜的买入/卖出详情。

    Args:
        symbol: 6位股票代码

    Returns:
        龙虎榜数据字典
    """
    try:
        date_df = ak.stock_lhb_stock_detail_date_em(symbol=symbol)
    except Exception as e:
        print(f"[龙虎榜] stock_lhb_stock_detail_date_em: {e}")
        traceback.print_exc()
        return {"状态": f"查询失败: {type(e).__name__}", "近期上榜": False, "错误": str(e)}

    if date_df is None or date_df.empty:
        return {"状态": "近期无龙虎榜记录", "近期上榜": False}

    dates = date_df.iloc[:, 0].astype(str).tolist()
    latest_date = dates[0] if dates else None

    if not latest_date:
        return {"状态": "近期无龙虎榜记录", "近期上榜": False}

    latest_date_fmt = latest_date.replace("-", "")

    result = {
        "近期上榜": True,
        "最近上榜日期": latest_date,
        "近30天上榜次数": len([d for d in dates[:30]]),
    }

    try:
        buy_df = ak.stock_lhb_stock_detail_em(
            symbol=symbol, date=latest_date_fmt, flag="买入"
        )
        result["买入席位"] = _parse_seats(buy_df)
    except Exception as e:
        print(f"[龙虎榜] 买入席位获取失败: {e}")
        result["买入席位"] = []

    try:
        sell_df = ak.stock_lhb_stock_detail_em(
            symbol=symbol, date=latest_date_fmt, flag="卖出"
        )
        result["卖出席位"] = _parse_seats(sell_df)
    except Exception as e:
        print(f"[龙虎榜] 卖出席位获取失败: {e}")
        result["卖出席位"] = []

    buy_total = sum(s.get("买入金额", 0) for s in result.get("买入席位", []))
    sell_total = sum(s.get("卖出金额", 0) for s in result.get("卖出席位", []))
    result["净买入金额"] = round(buy_total - sell_total, 2)

    has_institution = any(
        "机构" in s.get("名称", "") for s in result.get("买入席位", [])
    )
    result["是否有机构参与"] = has_institution

    return result


def _parse_seats(df) -> list:
    """解析营业部席位数据。"""
    if df is None or df.empty:
        return []

    seats = []
    for _, row in df.head(5).iterrows():
        seat = {
            "名称": str(row.iloc[1]) if len(row) > 1 else "",
            "买入金额": _safe_float(row.get("买入金额", row.iloc[2] if len(row) > 2 else 0)),
            "卖出金额": _safe_float(row.get("卖出金额", 0)),
            "净额": _safe_float(row.get("净额", row.iloc[-1] if len(row) > 0 else 0)),
        }
        seats.append(seat)

    return seats


def _safe_float(val, default=0):
    try:
        if val is None or val == "":
            return default
        return round(float(val), 2)
    except (ValueError, TypeError):
        return default
