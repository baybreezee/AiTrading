"""数据采集统一入口

串联所有数据模块，一次性获取单只股票的全维度数据。
全部使用单股接口，跳过大盘全量下载（可选开启）。
每个模块独立 try/except，失败不会中断后续模块。
"""

import traceback

from data.realtime import fetch_realtime_quote, fetch_kline
from data.orderbook import fetch_orderbook
from data.valuation import fetch_valuation
from data.indicators import calculate_all_indicators
from data.capital_flow import fetch_capital_flow
from data.key_levels import calculate_key_levels
from data.stop_levels import calculate_stop_levels
from data.lhb import fetch_lhb
from data.limit_up import fetch_limit_info
from data.industry import fetch_industry_analysis
from data.news import fetch_stock_news
from data.market_overview import fetch_market_overview
from config.settings import settings
from utils.helpers import request_pause


def fetch_all_data(
    symbol: str,
    include_market: bool = False,
    progress_callback=None,
) -> dict:
    """获取单只股票的全部分析数据。

    Args:
        symbol: 股票代码
        include_market: 是否加载大盘数据（默认关闭）
        progress_callback: 进度回调 callback(step_name, step_num, total_steps)

    Returns:
        包含全部模块数据的字典
    """
    total_steps = 12 + (1 if include_market else 0)
    step = 0
    result = {}
    fetch_errors = []

    def _report(name):
        nonlocal step
        step += 1
        if progress_callback:
            progress_callback(name, step, total_steps)

    # ---------- 1. 实时行情（雪球单股） ----------
    _report("获取实时行情")
    try:
        realtime = fetch_realtime_quote(symbol)
        result["实时行情"] = realtime
    except Exception as e:
        err = f"实时行情: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        realtime = {"名称": "", "代码": symbol, "最新价": 0, "涨跌幅": 0}
        result["实时行情"] = {**realtime, "错误": str(e)}

    stock_name = realtime.get("名称", "")
    current_price = realtime.get("最新价", 0)
    change_pct = realtime.get("涨跌幅", 0)

    # ---------- 2. K线数据（东财单股，提前获取以便兜底 current_price） ----------
    _report("获取K线数据")
    kline_df = None
    try:
        kline_df = fetch_kline(symbol, days=settings.kline_days)
        result["_kline_df"] = kline_df
    except Exception as e:
        err = f"K线数据: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()

    # 如果实时行情失败导致 current_price=0，用K线最后一天兜底
    if current_price <= 0 and kline_df is not None and not kline_df.empty:
        current_price = float(kline_df["close"].iloc[-1])
        print(f"[兜底] 用K线最后收盘价作为当前价: {current_price}")
    if not stock_name and kline_df is not None and not kline_df.empty:
        stock_name = realtime.get("名称", "")

    request_pause()

    # ---------- 3. 盘口分析（东财单股） ----------
    _report("获取盘口数据")
    try:
        result["盘口分析"] = fetch_orderbook(symbol)
    except Exception as e:
        err = f"盘口分析: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["盘口分析"] = {"错误": str(e)}

    request_pause()

    # ---------- 4. 估值分析（百度股市通 + realtime兜底） ----------
    _report("获取估值数据")
    try:
        result["估值分析"] = fetch_valuation(symbol, realtime=realtime)
    except Exception as e:
        err = f"估值分析: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["估值分析"] = {"错误": str(e)}

    request_pause()

    # ---------- 5. 技术指标（本地计算，使用已获取的K线） ----------
    _report("计算技术指标")
    try:
        if kline_df is not None:
            result["技术指标"] = calculate_all_indicators(kline_df)
        else:
            result["技术指标"] = {"错误": "无K线数据"}
    except Exception as e:
        err = f"技术指标: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["技术指标"] = {"错误": str(e)}

    # ---------- 6. 资金流向（东财单股） ----------
    _report("获取资金流向")
    try:
        result["资金流向"] = fetch_capital_flow(symbol)
    except Exception as e:
        err = f"资金流向: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["资金流向"] = {"错误": str(e)}

    # ---------- 7. 关键价位（本地计算） ----------
    _report("计算关键价位")
    key_levels = {"支撑位": [], "压力位": []}
    try:
        if kline_df is not None and current_price > 0:
            key_levels = calculate_key_levels(kline_df, current_price)
        result["关键价位"] = key_levels
    except Exception as e:
        err = f"关键价位: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["关键价位"] = {"错误": str(e)}

    # ---------- 8. 止损止盈（本地计算） ----------
    _report("计算止损止盈")
    try:
        if kline_df is not None and current_price > 0:
            result["止损止盈"] = calculate_stop_levels(
                kline_df,
                current_price,
                supports=key_levels.get("支撑位", []),
                resistances=key_levels.get("压力位", []),
            )
        else:
            result["止损止盈"] = {"错误": "无K线数据或价格为0，无法计算"}
    except Exception as e:
        err = f"止损止盈: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["止损止盈"] = {"错误": str(e)}

    request_pause()

    # ---------- 9. 龙虎榜（东财单股） ----------
    _report("查询龙虎榜")
    try:
        result["龙虎榜"] = fetch_lhb(symbol)
    except Exception as e:
        err = f"龙虎榜: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["龙虎榜"] = {"状态": f"查询失败: {e}", "近期上榜": False, "错误": str(e)}

    # ---------- 10. 封单强度（条件触发） ----------
    _report("检查封单强度")
    try:
        result["封单强度"] = fetch_limit_info(symbol, change_pct)
    except Exception as e:
        err = f"封单强度: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["封单强度"] = {"触发": False, "错误": str(e)}

    request_pause()

    # ---------- 11. 行业对比（东财单股查行业） ----------
    _report("获取行业对比")
    try:
        result["行业对比"] = fetch_industry_analysis(symbol, stock_name)
    except Exception as e:
        err = f"行业对比: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["行业对比"] = {"所属行业": "", "错误": str(e)}

    request_pause()

    # ---------- 12. 新闻舆情（东财单股） ----------
    _report("获取新闻舆情")
    try:
        result["新闻舆情"] = fetch_stock_news(symbol, stock_name, days=settings.news_days)
    except Exception as e:
        err = f"新闻舆情: {e}"
        fetch_errors.append(err)
        print(f"[ERROR] {err}")
        traceback.print_exc()
        result["新闻舆情"] = {"错误": str(e)}

    # ---------- 13. 大盘环境（可选） ----------
    if include_market:
        _report("获取大盘环境")
        try:
            result["大盘环境"] = fetch_market_overview()
        except Exception as e:
            err = f"大盘环境: {e}"
            fetch_errors.append(err)
            print(f"[ERROR] {err}")
            traceback.print_exc()
            result["大盘环境"] = {"错误": str(e)}
    else:
        result["大盘环境"] = None

    # 汇总所有 fetcher 层面的错误
    if fetch_errors:
        result["_fetch_errors"] = fetch_errors
        print(f"\n{'='*50}")
        print(f"数据采集完成，共 {len(fetch_errors)} 个模块出现错误:")
        for i, e in enumerate(fetch_errors, 1):
            print(f"  {i}. {e}")
        print(f"{'='*50}\n")

    return result
