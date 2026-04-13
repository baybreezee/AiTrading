"""模块六：大盘环境"""

import akshare as ak


def fetch_market_overview() -> dict:
    """获取大盘环境数据：指数、情绪、涨跌统计。"""
    result = {}

    result["指数行情"] = _fetch_major_indices()
    result["市场统计"] = _fetch_market_stats()
    result["市场情绪"] = _evaluate_sentiment(result)

    return result


def _fetch_major_indices() -> dict:
    """获取三大指数行情。"""
    indices = {}
    try:
        df = ak.stock_zh_index_spot_em(symbol="上证系列指数")
        sh_row = df[df["代码"] == "000001"]
        if not sh_row.empty:
            row = sh_row.iloc[0]
            indices["上证指数"] = {
                "最新点位": float(row.get("最新价", 0)),
                "涨跌幅": float(row.get("涨跌幅", 0)),
                "成交额(亿)": round(float(row.get("成交额", 0)) / 1e8, 2),
            }
    except Exception:
        indices["上证指数"] = {"最新点位": "获取失败"}

    try:
        df = ak.stock_zh_index_spot_em(symbol="深证系列指数")

        sz_row = df[df["代码"] == "399001"]
        if not sz_row.empty:
            row = sz_row.iloc[0]
            indices["深证成指"] = {
                "最新点位": float(row.get("最新价", 0)),
                "涨跌幅": float(row.get("涨跌幅", 0)),
            }

        cy_row = df[df["代码"] == "399006"]
        if not cy_row.empty:
            row = cy_row.iloc[0]
            indices["创业板指"] = {
                "最新点位": float(row.get("最新价", 0)),
                "涨跌幅": float(row.get("涨跌幅", 0)),
            }
    except Exception:
        indices["深证成指"] = {"最新点位": "获取失败"}
        indices["创业板指"] = {"最新点位": "获取失败"}

    return indices


def _fetch_market_stats() -> dict:
    """获取涨跌家数统计。"""
    try:
        df = ak.stock_zh_a_spot_em()
        total = len(df)
        up_count = len(df[df["涨跌幅"] > 0])
        down_count = len(df[df["涨跌幅"] < 0])
        flat_count = total - up_count - down_count

        limit_up = len(df[df["涨跌幅"] >= 9.9])
        limit_down = len(df[df["涨跌幅"] <= -9.9])

        total_amount = round(df["成交额"].astype(float).sum() / 1e8, 2)

        return {
            "总股票数": total,
            "上涨家数": up_count,
            "下跌家数": down_count,
            "平盘家数": flat_count,
            "涨停数": limit_up,
            "跌停数": limit_down,
            "两市成交额(亿)": total_amount,
        }
    except Exception:
        return {"获取状态": "失败"}


def _evaluate_sentiment(data: dict) -> str:
    """根据市场数据综合评估情绪。"""
    stats = data.get("市场统计", {})
    indices = data.get("指数行情", {})

    up = stats.get("上涨家数", 0)
    down = stats.get("下跌家数", 0)
    limit_up = stats.get("涨停数", 0)
    limit_down = stats.get("跌停数", 0)

    score = 50

    if isinstance(up, (int, float)) and isinstance(down, (int, float)) and down > 0:
        ratio = up / down
        if ratio > 3:
            score += 20
        elif ratio > 1.5:
            score += 10
        elif ratio < 0.3:
            score -= 20
        elif ratio < 0.66:
            score -= 10

    if isinstance(limit_up, (int, float)):
        if limit_up > 50:
            score += 15
        elif limit_up > 20:
            score += 5
    if isinstance(limit_down, (int, float)):
        if limit_down > 50:
            score -= 15
        elif limit_down > 20:
            score -= 5

    sh_info = indices.get("上证指数", {})
    sh_change = sh_info.get("涨跌幅", 0)
    if isinstance(sh_change, (int, float)):
        if sh_change > 2:
            score += 15
        elif sh_change > 0.5:
            score += 5
        elif sh_change < -2:
            score -= 15
        elif sh_change < -0.5:
            score -= 5

    if score >= 80:
        return "过热（注意风险）"
    elif score >= 65:
        return "亢奋"
    elif score >= 50:
        return "正常偏强"
    elif score >= 35:
        return "正常偏弱"
    elif score >= 20:
        return "低迷"
    else:
        return "冰点（可能有机会）"
