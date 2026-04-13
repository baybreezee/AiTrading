"""模块十：行业对比（优先单股接口查行业）"""

import traceback
import akshare as ak

from utils.helpers import retry

ROMAN_MAP = {
    "II": "Ⅱ", "III": "Ⅲ", "IV": "Ⅳ",
    "Ii": "Ⅱ", "Iii": "Ⅲ",
}


def fetch_industry_analysis(symbol: str, stock_name: str = "") -> dict:
    """获取个股所属行业的对比分析数据。"""
    result = {}
    errors = []

    industry_name = _find_industry(symbol, errors)
    result["所属行业"] = industry_name

    if industry_name:
        result["同行个股"] = _fetch_industry_peers(industry_name, symbol, errors)
    else:
        result["同行个股"] = {"行业内排名": "未知", "行业个股数": 0, "个股列表": []}

    if errors:
        result["错误"] = "; ".join(errors)

    return result


def _normalize_industry_name(name: str) -> str:
    """标准化行业名中的罗马数字，如 '白酒II' → '白酒Ⅱ'"""
    for ascii_ver, roman_ver in ROMAN_MAP.items():
        if name.endswith(ascii_ver):
            name = name[: -len(ascii_ver)] + roman_ver
    return name


def _find_industry(symbol: str, errors: list) -> str:
    """查找股票所属行业。优先用单股接口，带重试。"""
    try:
        df = _get_individual_info_with_retry(symbol)
        if df is not None and not df.empty:
            for _, row in df.iterrows():
                item = str(row.get("item", ""))
                if "行业" in item:
                    raw_name = str(row.get("value", ""))
                    return _normalize_industry_name(raw_name)
    except Exception as e:
        errors.append(f"stock_individual_info_em: {e}")
        traceback.print_exc()

    return ""


@retry(max_retries=2, base_delay=1.5, jitter=1.5)
def _get_individual_info_with_retry(symbol: str):
    return ak.stock_individual_info_em(symbol=symbol)


def _fetch_industry_peers(industry_name: str, symbol: str, errors: list) -> dict:
    """获取同行业个股表现，带重试。"""
    try:
        df = _get_industry_cons_with_retry(industry_name)

        df["涨跌幅"] = df["涨跌幅"].astype(float)
        df = df.sort_values("涨跌幅", ascending=False).reset_index(drop=True)

        peers = []
        for _, row in df.head(5).iterrows():
            peers.append({
                "代码": row.get("代码", ""),
                "名称": row.get("名称", ""),
                "涨跌幅": float(row.get("涨跌幅", 0)),
                "是否本股": row.get("代码", "") == symbol,
            })

        for _, row in df.tail(3).iterrows():
            if row.get("代码", "") not in [p["代码"] for p in peers]:
                peers.append({
                    "代码": row.get("代码", ""),
                    "名称": row.get("名称", ""),
                    "涨跌幅": float(row.get("涨跌幅", 0)),
                    "是否本股": row.get("代码", "") == symbol,
                })

        target_rows = df[df["代码"] == symbol]
        target_rank = "未知"
        if not target_rows.empty:
            target_rank = f"{target_rows.index[0] + 1}/{len(df)}"

        return {
            "行业内排名": target_rank,
            "行业个股数": len(df),
            "个股列表": peers,
        }
    except Exception as e:
        errors.append(f"行业板块 '{industry_name}' 成分股获取失败: {e}")
        traceback.print_exc()
        return {"行业内排名": "获取失败", "行业个股数": 0, "个股列表": []}


@retry(max_retries=2, base_delay=1.5, jitter=1.5)
def _get_industry_cons_with_retry(industry_name: str):
    return ak.stock_board_industry_cons_em(symbol=industry_name)
