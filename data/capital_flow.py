"""模块四：资金流向"""

import traceback
import akshare as ak


def _detect_market(symbol: str) -> str:
    """根据代码前缀自动判断 sh/sz 市场。"""
    if symbol.startswith(("6", "9")):
        return "sh"
    return "sz"


def fetch_capital_flow(symbol: str) -> dict:
    """获取个股资金流向数据。"""
    result = {}
    market = _detect_market(symbol)

    try:
        df = ak.stock_individual_fund_flow(stock=symbol, market=market)
    except Exception as e1:
        alt_market = "sz" if market == "sh" else "sh"
        try:
            df = ak.stock_individual_fund_flow(stock=symbol, market=alt_market)
        except Exception as e2:
            err_msg = f"stock_individual_fund_flow 失败 ({market}: {e1}; {alt_market}: {e2})"
            print(f"[资金流向] {err_msg}")
            traceback.print_exc()
            r = _empty_capital_flow()
            r["错误"] = err_msg
            return r

    if df is None or df.empty:
        r = _empty_capital_flow()
        r["错误"] = "返回数据为空"
        return r

    latest = df.iloc[-1]

    result["今日主力净流入"] = _safe_float(latest, "主力净流入-净额")
    result["今日超大单净流入"] = _safe_float(latest, "超大单净流入-净额")
    result["今日大单净流入"] = _safe_float(latest, "大单净流入-净额")
    result["今日中单净流入"] = _safe_float(latest, "中单净流入-净额")
    result["今日小单净流入"] = _safe_float(latest, "小单净流入-净额")

    if "主力净流入-净额" in df.columns:
        recent_5 = df.tail(5)
        result["近5日主力净流入"] = round(
            recent_5["主力净流入-净额"].astype(float).sum(), 2
        )
        recent_20 = df.tail(20)
        result["近20日主力净流入"] = round(
            recent_20["主力净流入-净额"].astype(float).sum(), 2
        )
    else:
        result["近5日主力净流入"] = 0
        result["近20日主力净流入"] = 0

    return result


def fetch_north_flow() -> dict:
    """获取北向资金（沪深股通）今日流向。"""
    try:
        df = ak.stock_hsgt_north_net_flow_in_em(symbol="北上")
        if df is None or df.empty:
            return {"北向资金今日净流入": 0, "北向资金近5日": 0}

        latest = df.iloc[-1]
        net_flow = float(latest.get("当日净流入", latest.iloc[-1]))
        recent_5_sum = df.tail(5).iloc[:, -1].astype(float).sum()

        return {
            "北向资金今日净流入": round(net_flow, 2),
            "北向资金近5日": round(recent_5_sum, 2),
        }
    except Exception as e:
        print(f"[北向资金] stock_hsgt_north_net_flow_in_em: {e}")
        traceback.print_exc()
        return {"北向资金今日净流入": "获取失败", "北向资金近5日": "获取失败"}


def _safe_float(row, key, default=0):
    try:
        return round(float(row.get(key, default)), 2)
    except (ValueError, TypeError):
        return default


def _empty_capital_flow():
    return {
        "今日主力净流入": 0,
        "今日超大单净流入": 0,
        "今日大单净流入": 0,
        "今日中单净流入": 0,
        "今日小单净流入": 0,
        "近5日主力净流入": 0,
        "近20日主力净流入": 0,
    }
