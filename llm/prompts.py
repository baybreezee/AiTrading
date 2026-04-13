"""Prompt 模板管理"""

import json

SYSTEM_PROMPT = """你是一位拥有20年A股实战经验的资深股票分析师。你的分析风格严谨、客观，善于从多维度数据中发现机会和风险。

你的分析原则：
1. 永远基于提供的真实数据分析，不编造任何数据
2. 看多和看空的理由都要客观陈述
3. 风险提示是必须的，不能只说好话
4. 给出的止损止盈价位必须合理（止损低于当前价，止盈高于当前价）
5. 仓位建议必须在 0-100 之间，高风险时建议轻仓
6. 置信度 1-10 分要实事求是，不确定时给低分
7. 如果某个维度数据缺失，跳过该维度分析，不要编造

你必须严格按照指定的 JSON 格式输出分析结果，不要输出其他内容。"""


def build_analysis_prompt(data: dict, position_info: str = "未持有") -> str:
    """构建完整的分析 Prompt。"""
    realtime = data.get("实时行情", {})
    orderbook = data.get("盘口分析", {})
    valuation = data.get("估值分析", {})
    indicators = data.get("技术指标", {})
    capital = data.get("资金流向", {})
    key_levels = data.get("关键价位", {})
    stop_levels = data.get("止损止盈", {})
    lhb = data.get("龙虎榜", {})
    limit_up = data.get("封单强度", {})
    industry = data.get("行业对比", {})
    news = data.get("新闻舆情", {})
    market = data.get("大盘环境")

    prompt = f"""请根据以下多维度数据，对该股票进行全面分析，并给出交易建议。

═══════════════════════════════════════
第1步：实时行情
═══════════════════════════════════════
- 股票: {realtime.get('名称', '')}({realtime.get('代码', '')})
- 当前价: {realtime.get('最新价', 0)} 元
- 涨跌幅: {realtime.get('涨跌幅', 0)}%
- 涨跌额: {realtime.get('涨跌额', 0)} 元
- 成交额: {_format_amount(realtime.get('成交额', 0))}
- 振幅: {realtime.get('振幅', 0)}%
- 换手率: {realtime.get('换手率', 0)}%
- 市盈率(TTM): {realtime.get('市盈率', 0)}
- 市净率: {realtime.get('市净率', 0)}
- 总市值: {_format_amount(realtime.get('总市值', 0))}
- 52周最高: {realtime.get('52周最高', 0)} | 52周最低: {realtime.get('52周最低', 0)}

═══════════════════════════════════════
第2步：盘口分析
═══════════════════════════════════════
- 买盘总量: {orderbook.get('买盘总量', 0)}
- 卖盘总量: {orderbook.get('卖盘总量', 0)}
- 买卖比: {orderbook.get('买卖比', 0)}
- 委比: {orderbook.get('委比', 0)}%

═══════════════════════════════════════
第3步：估值分析
═══════════════════════════════════════
- PE(TTM): {valuation.get('PE_TTM', 0)} | 历史百分位: {valuation.get('PE百分位', '未知')}
- PB: {valuation.get('PB', 0)} | 历史百分位: {valuation.get('PB百分位', '未知')}
- PS(TTM): {valuation.get('PS_TTM', 0)} | 历史百分位: {valuation.get('PS百分位', '未知')}
- 股息率(TTM): {valuation.get('股息率_TTM', 0)}%
- 估值评级: {valuation.get('估值评级', '未知')}

═══════════════════════════════════════
第4步：技术指标
═══════════════════════════════════════
【趋势指标】
{json.dumps(indicators.get('趋势指标', {}), ensure_ascii=False, indent=2)}

【震荡指标】
{json.dumps(indicators.get('震荡指标', {}), ensure_ascii=False, indent=2)}

【通道与波动】
{json.dumps(indicators.get('通道与波动', {}), ensure_ascii=False, indent=2)}

【量能指标】
{json.dumps(indicators.get('量能指标', {}), ensure_ascii=False, indent=2)}

【K线形态】
{json.dumps(indicators.get('K线形态', {}), ensure_ascii=False, indent=2)}

═══════════════════════════════════════
第5步：资金流向
═══════════════════════════════════════
- 今日主力净流入: {_format_amount(capital.get('今日主力净流入', 0))}
- 今日超大单净流入: {_format_amount(capital.get('今日超大单净流入', 0))}
- 近5日主力净流入: {_format_amount(capital.get('近5日主力净流入', 0))}
- 近20日主力净流入: {_format_amount(capital.get('近20日主力净流入', 0))}

═══════════════════════════════════════
第6步：关键价位
═══════════════════════════════════════
- 支撑位: {json.dumps(key_levels.get('支撑位', []), ensure_ascii=False)}
- 压力位: {json.dumps(key_levels.get('压力位', []), ensure_ascii=False)}
- 距最近支撑: {key_levels.get('距最近支撑', '未知')}
- 距最近压力: {key_levels.get('距最近压力', '未知')}
- 近期缺口: {json.dumps(key_levels.get('近期缺口', []), ensure_ascii=False)}

═══════════════════════════════════════
第7步：止损止盈参考（系统计算）
═══════════════════════════════════════
{json.dumps(stop_levels, ensure_ascii=False, indent=2)}

═══════════════════════════════════════
第8步：龙虎榜
═══════════════════════════════════════
{_format_lhb(lhb)}

═══════════════════════════════════════
第9步：封单强度
═══════════════════════════════════════
{json.dumps(limit_up, ensure_ascii=False, indent=2)}

═══════════════════════════════════════
第10步：行业对比
═══════════════════════════════════════
- 所属行业: {industry.get('所属行业', '未知')}
- 行业详情:
{json.dumps(industry.get('同行个股', {}), ensure_ascii=False, indent=2)}

═══════════════════════════════════════
第11步：新闻舆情
═══════════════════════════════════════
【个股新闻】
{_format_news(news.get('个股新闻', []))}

【公司公告】
{_format_news(news.get('公司公告', []))}

【研报信息】
{_format_news(news.get('研报信息', []))}"""

    if market:
        prompt += f"""

═══════════════════════════════════════
第12步：大盘环境
═══════════════════════════════════════
{json.dumps(market.get('指数行情', {}), ensure_ascii=False, indent=2)}

市场统计:
{json.dumps(market.get('市场统计', {}), ensure_ascii=False, indent=2)}

市场情绪: {market.get('市场情绪', '未知')}"""

    prompt += f"""

═══════════════════════════════════════
当前持仓状态: {position_info}
═══════════════════════════════════════

请严格按以下 JSON 格式输出你的分析结果（只输出 JSON，不要输出其他内容）：

{{
  "stock": {{
    "code": "股票代码",
    "name": "股票名称"
  }},
  "analysis": {{
    "valuation_view": "估值分析（1-2句话，结合历史百分位判断高估/低估）",
    "technical_view": "技术面综合分析（2-3句话，整合趋势+震荡+量能+形态）",
    "capital_view": "资金面分析（1-2句话）",
    "lhb_view": "龙虎榜分析（1-2句话，无数据则写'近期无龙虎榜记录'）",
    "sentiment_view": "新闻舆情分析（1-2句话）",
    "industry_view": "行业分析（1-2句话）",
    "key_levels_view": "关键价位分析（1-2句话）",
    "market_env": "大盘分析（如有数据；无则写'未加载大盘数据'）"
  }},
  "recommendation": {{
    "trend": "看多/看空/震荡",
    "action": "强烈买入/买入/持有/观望/卖出/强烈卖出",
    "position_pct": 30,
    "suggested_entry": "建议入场价格或区间",
    "stop_loss": {{
      "aggressive": 0.00,
      "conservative": 0.00,
      "suggested": "建议止损价或区间"
    }},
    "take_profit": {{
      "target_1": 0.00,
      "target_2": 0.00,
      "suggested": "建议止盈策略"
    }},
    "risk_reward_ratio": 2.0,
    "confidence": 7,
    "time_horizon": "持仓周期建议"
  }},
  "bull_factors": ["看多因素1", "看多因素2", "看多因素3"],
  "bear_factors": ["看空因素1", "看空因素2"],
  "reasoning": "综合分析总结（3-5句话）",
  "risk_warning": "主要风险提示（2-3个具体风险点）",
  "disclaimer": "以上分析仅供参考，不构成投资建议。投资有风险，入市需谨慎。"
}}"""

    return prompt


def _format_amount(amount) -> str:
    try:
        amount = float(amount)
    except (ValueError, TypeError):
        return str(amount)

    abs_amount = abs(amount)
    sign = "-" if amount < 0 else ""

    if abs_amount >= 1e8:
        return f"{sign}{abs_amount / 1e8:.2f}亿"
    elif abs_amount >= 1e4:
        return f"{sign}{abs_amount / 1e4:.2f}万"
    else:
        return f"{sign}{abs_amount:.2f}"


def _format_news(news_list: list) -> str:
    if not news_list:
        return "暂无数据"

    lines = []
    for item in news_list:
        if isinstance(item, dict):
            title = item.get("标题", item.get("机构", ""))
            time_str = item.get("发布时间", item.get("日期", ""))
            lines.append(f"  - [{time_str}] {title}")
        else:
            lines.append(f"  - {item}")

    return "\n".join(lines)


def _format_lhb(lhb: dict) -> str:
    if not lhb.get("近期上榜", False):
        return f"状态: {lhb.get('状态', '近期无龙虎榜记录')}"

    lines = [
        f"最近上榜日期: {lhb.get('最近上榜日期', '')}",
        f"净买入金额: {_format_amount(lhb.get('净买入金额', 0))}",
        f"是否有机构参与: {'是' if lhb.get('是否有机构参与') else '否'}",
    ]

    buy_seats = lhb.get("买入席位", [])
    if buy_seats:
        lines.append("买入前5席位:")
        for s in buy_seats[:5]:
            lines.append(f"  - {s.get('名称', '')}: {_format_amount(s.get('买入金额', 0))}")

    sell_seats = lhb.get("卖出席位", [])
    if sell_seats:
        lines.append("卖出前5席位:")
        for s in sell_seats[:5]:
            lines.append(f"  - {s.get('名称', '')}: {_format_amount(s.get('卖出金额', 0))}")

    return "\n".join(lines)
