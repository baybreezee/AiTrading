"""模块十一：新闻舆情采集"""

import traceback
import akshare as ak

from utils.helpers import retry


def fetch_stock_news(symbol: str, stock_name: str = "", days: int = 3) -> dict:
    """获取个股相关新闻和公告。"""
    result = {}
    errors = []

    result["个股新闻"] = _fetch_individual_news(symbol, errors)
    result["公司公告"] = _fetch_announcements(symbol, errors)
    result["研报信息"] = _fetch_research_reports(symbol, errors)

    if errors:
        result["错误"] = "; ".join(errors)

    return result


def _fetch_individual_news(symbol: str, errors: list, limit: int = 5) -> list:
    """获取个股新闻，带重试。stock_news_em 在某些 akshare + pandas/pyarrow
    版本组合下会触发 regex 错误，这里做兼容处理。"""
    try:
        df = _get_news_with_retry(symbol)
        if df is None or df.empty:
            return [{"标题": "暂无相关新闻", "时间": "", "来源": ""}]

        news_list = []
        for _, row in df.head(limit).iterrows():
            title = ""
            content = ""
            pub_time = ""
            source = ""
            for col in row.index:
                col_str = str(col)
                if "标题" in col_str:
                    title = str(row[col])
                elif "内容" in col_str:
                    content = str(row[col])[:200]
                elif "时间" in col_str or "日期" in col_str:
                    pub_time = str(row[col])
                elif "来源" in col_str:
                    source = str(row[col])
            news_list.append({
                "标题": title, "内容摘要": content,
                "发布时间": pub_time, "来源": source,
            })

        return news_list
    except Exception as e:
        err_msg = f"stock_news_em: {e}"
        errors.append(err_msg)
        print(f"[新闻] {err_msg}")
        traceback.print_exc()
        return [{"标题": f"新闻获取失败: {type(e).__name__}", "时间": "", "来源": ""}]


@retry(max_retries=1, base_delay=1.0, jitter=1.0)
def _get_news_with_retry(symbol: str):
    return ak.stock_news_em(symbol=symbol)


def _fetch_announcements(symbol: str, errors: list, limit: int = 3) -> list:
    """获取公告。stock_notice_report 对部分股票代码不在内置 map 里会
    KeyError，这里 catch 后优雅降级。"""
    try:
        df = ak.stock_notice_report(symbol=symbol)
        if df is None or df.empty:
            return [{"标题": "暂无公告", "日期": ""}]

        announcements = []
        for _, row in df.head(limit).iterrows():
            title = str(row.iloc[0]) if len(row) > 0 else ""
            date_val = str(row.iloc[1]) if len(row) > 1 else ""
            for col in row.index:
                col_str = str(col)
                if "标题" in col_str:
                    title = str(row[col])
                elif "日期" in col_str:
                    date_val = str(row[col])
            announcements.append({"标题": title, "日期": date_val})

        return announcements
    except KeyError:
        return [{"标题": "该股票暂无公告数据", "日期": ""}]
    except Exception as e:
        err_msg = f"stock_notice_report: {e}"
        errors.append(err_msg)
        print(f"[公告] {err_msg}")
        traceback.print_exc()
        return [{"标题": f"公告获取失败: {type(e).__name__}", "日期": ""}]


def _fetch_research_reports(symbol: str, errors: list, limit: int = 3) -> list:
    """获取研报/盈利预测。接口返回 None 时优雅降级。"""
    try:
        df = ak.stock_profit_forecast_em(symbol=symbol)
        if df is None or df.empty:
            return [{"机构": "暂无研报", "评级": "", "目标价": ""}]

        reports = []
        for _, row in df.head(limit).iterrows():
            reports.append({
                "机构": str(row.get("研究机构", "")),
                "评级": str(row.get("最新评级", "")),
                "目标价": str(row.get("目标价", "")),
                "日期": str(row.get("报告日期", "")),
            })

        return reports
    except (TypeError, KeyError):
        return [{"机构": "暂无研报数据", "评级": "", "目标价": ""}]
    except Exception as e:
        err_msg = f"stock_profit_forecast_em: {e}"
        errors.append(err_msg)
        print(f"[研报] {err_msg}")
        traceback.print_exc()
        return [{"机构": f"研报获取失败: {type(e).__name__}", "评级": "", "目标价": ""}]
