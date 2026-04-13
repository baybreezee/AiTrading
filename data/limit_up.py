"""模块九：封单强度（条件触发）

仅在股票当日涨停或跌停时才有意义。
"""

import akshare as ak
from datetime import datetime


def fetch_limit_info(symbol: str, change_pct: float) -> dict:
    """获取涨停/跌停封单信息。

    仅当涨跌幅 ≥ 9.9% 或 ≤ -9.9% 时查询，否则跳过。

    Args:
        symbol: 6位股票代码
        change_pct: 当日涨跌幅(%)

    Returns:
        封单数据字典
    """
    if abs(change_pct) < 9.9:
        return {"触发": False, "说明": "未触及涨跌停，无封单数据"}

    today = datetime.now().strftime("%Y%m%d")

    if change_pct >= 9.9:
        return _fetch_zt_info(symbol, today)
    else:
        return _fetch_dt_info(symbol, today)


def _fetch_zt_info(symbol: str, date: str) -> dict:
    """查询涨停股池中的封单数据。"""
    try:
        df = ak.stock_zt_pool_em(date=date)
        if df is None or df.empty:
            return {"触发": True, "方向": "涨停", "说明": "涨停池数据暂不可用"}

        row = df[df["代码"] == symbol]
        if row.empty:
            return {"触发": True, "方向": "涨停", "说明": "未在涨停池中找到该股"}

        r = row.iloc[0]
        return {
            "触发": True,
            "方向": "涨停",
            "封板资金": _safe_float(r.get("封板资金", 0)),
            "首次封板时间": str(r.get("首次封板时间", "")),
            "最后封板时间": str(r.get("最后封板时间", "")),
            "炸板次数": int(r.get("炸板次数", 0)),
            "连板数": int(r.get("连板数", 0)),
            "所属行业": str(r.get("所属行业", "")),
            "涨停统计": str(r.get("涨停统计", "")),
        }
    except Exception as e:
        return {"触发": True, "方向": "涨停", "说明": f"查询失败: {e}"}


def _fetch_dt_info(symbol: str, date: str) -> dict:
    """查询跌停股池中的封单数据。"""
    try:
        df = ak.stock_zt_pool_dtgc_em(date=date)
        if df is None or df.empty:
            return {"触发": True, "方向": "跌停", "说明": "跌停池数据暂不可用"}

        row = df[df["代码"] == symbol]
        if row.empty:
            return {"触发": True, "方向": "跌停", "说明": "未在跌停池中找到该股"}

        r = row.iloc[0]
        return {
            "触发": True,
            "方向": "跌停",
            "封板资金": _safe_float(r.get("封板资金", 0)),
            "连续跌停天数": int(r.get("连续跌停天数", r.get("连板数", 0))),
            "所属行业": str(r.get("所属行业", "")),
        }
    except Exception as e:
        return {"触发": True, "方向": "跌停", "说明": f"查询失败: {e}"}


def _safe_float(val, default=0):
    try:
        if val is None or val == "":
            return default
        return round(float(val), 2)
    except (ValueError, TypeError):
        return default
