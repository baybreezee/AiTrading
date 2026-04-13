"""AI 智能股票分析助手 — Streamlit 前端"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import json

from data.fetcher import fetch_all_data
from analysis.analyzer import run_analysis
from utils.helpers import validate_symbol, format_large_number

# True = 只拉取并展示数据，不调 LLM；改 False 恢复完整 AI 分析
DATA_ONLY_MODE = False

# ─── 页面配置 ───
st.set_page_config(
    page_title="AI 智能股票分析助手",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .main-title { text-align: center; color: #1f77b4; margin-bottom: 0; }
    .sub-title { text-align: center; color: #666; font-size: 14px; margin-top: 0; }
</style>
""", unsafe_allow_html=True)

st.markdown("<h1 class='main-title'>AI 智能股票分析助手</h1>", unsafe_allow_html=True)
# st.markdown("<p class='sub-title'>基于 LLM 的 A 股单只股票全维度分析系统 · 全部单股接口 · 秒级响应</p>", unsafe_allow_html=True)
st.divider()

# ─── 侧边栏 ───
with st.sidebar:
    st.header("分析设置")

    symbol_input = st.text_input(
        "股票代码",
        value="600111",
        placeholder="输入6位股票代码",
        help="支持沪深A股代码",
    )

    position_type = st.radio("持仓状态", ["未持有", "已持有"], horizontal=True)
    position_info = "未持有"
    if position_type == "已持有":
        col_a, col_b = st.columns(2)
        with col_a:
            hold_shares = st.number_input("持有股数", min_value=100, step=100, value=1000)
        with col_b:
            cost_price = st.number_input("成本价", min_value=0.01, step=0.01, value=100.0)
        position_info = f"已持有 {hold_shares} 股，成本价 {cost_price} 元"

    include_market = st.checkbox("加载大盘数据（较慢，约30-60s）", value=False)

    only_data = st.checkbox(
        "仅数据采集（跳过 AI）",
        value=DATA_ONLY_MODE,
        help="勾选后只调用行情/财务等接口，不调大模型，便于排查数据问题。",
    )

    st.divider()
    analyze_btn = st.button("🔍 开始分析", use_container_width=True, type="primary")

    st.divider()
    st.caption("⚠️ 免责声明")
    st.caption("本系统仅供学习研究，所有分析不构成投资建议。投资有风险，入市需谨慎。")


# ─── 图表构建 ───
def _build_kline_chart(df: pd.DataFrame, title: str) -> go.Figure:
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        vertical_spacing=0.03, row_heights=[0.7, 0.3],
    )

    fig.add_trace(
        go.Candlestick(
            x=df["date"], open=df["open"], high=df["high"],
            low=df["low"], close=df["close"], name="K线",
            increasing_line_color="#ff4444", decreasing_line_color="#00aa00",
            increasing_fillcolor="#ff4444", decreasing_fillcolor="#00aa00",
        ),
        row=1, col=1,
    )

    if len(df) >= 5:
        fig.add_trace(go.Scatter(
            x=df["date"], y=df["close"].rolling(5).mean(),
            name="MA5", line=dict(color="#f0ad4e", width=1),
        ), row=1, col=1)
    if len(df) >= 20:
        fig.add_trace(go.Scatter(
            x=df["date"], y=df["close"].rolling(20).mean(),
            name="MA20", line=dict(color="#5bc0de", width=1),
        ), row=1, col=1)
    if len(df) >= 60:
        fig.add_trace(go.Scatter(
            x=df["date"], y=df["close"].rolling(60).mean(),
            name="MA60", line=dict(color="#d9534f", width=1),
        ), row=1, col=1)

    colors = ["#ff4444" if r["close"] >= r["open"] else "#00aa00" for _, r in df.iterrows()]
    fig.add_trace(
        go.Bar(x=df["date"], y=df["volume"], name="成交量", marker_color=colors),
        row=2, col=1,
    )

    fig.update_layout(
        title=f"{title} — K线走势",
        xaxis_rangeslider_visible=False,
        height=600,
        template="plotly_white",
        legend=dict(orientation="h", y=1.02, x=0.5, xanchor="center"),
    )
    fig.update_xaxes(type="category", row=1, col=1)
    fig.update_xaxes(type="category", row=2, col=1)

    return fig


# ─── 数据渲染 ───
def _render_orderbook(data: dict):
    if "错误" in data:
        st.warning(f"盘口数据获取失败: {data['错误']}")
        return
    if data.get("提示"):
        st.info(data["提示"])
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("买盘总量", f"{data.get('买盘总量', 0):.0f}")
    col2.metric("卖盘总量", f"{data.get('卖盘总量', 0):.0f}")
    col3.metric("买卖比", f"{data.get('买卖比', 0)}")
    col4.metric("委比", f"{data.get('委比', 0)}%")


def _render_valuation(data: dict):
    if data.get("错误"):
        st.warning(f"估值数据获取失败: {data['错误']}")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("PE(TTM)", f"{data.get('PE_TTM', 0)}", data.get("PE百分位", ""))
    col2.metric("PB", f"{data.get('PB', 0)}", data.get("PB百分位", ""))
    col3.metric("PS(TTM)", f"{data.get('PS_TTM', 0)}", data.get("PS百分位", ""))
    col4.metric("股息率", f"{data.get('股息率_TTM', 0)}%")

    rating = data.get("估值评级", "")
    if rating:
        color_map = {"严重低估": "🟢", "低估": "🟢", "合理": "🟡", "高估": "🔴", "严重高估": "🔴"}
        st.info(f"📊 估值评级: {color_map.get(rating, '')} **{rating}**")


def _render_indicators(data: dict):
    for category, values in data.items():
        if isinstance(values, dict):
            st.markdown(f"**{category}**")
            items = list(values.items())
            cols = st.columns(min(len(items), 4))
            for i, (k, v) in enumerate(items):
                cols[i % len(cols)].metric(k, str(v))
            st.markdown("---")


def _render_capital_flow(data: dict):
    items = list(data.items())
    cols = st.columns(min(len(items), 3))
    for i, (key, value) in enumerate(items):
        if isinstance(value, (int, float)):
            icon = "🔴" if value > 0 else "🟢"
            cols[i % len(cols)].metric(key, f"{icon} {format_large_number(value)}")
        else:
            cols[i % len(cols)].metric(key, str(value))


def _render_key_levels(data: dict):
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**支撑位**")
        for s in data.get("支撑位", []):
            st.write(f"📍 {s.get('类型', '')}: ¥{s.get('价格', '')}")
    with col2:
        st.markdown("**压力位**")
        for r in data.get("压力位", []):
            st.write(f"📍 {r.get('类型', '')}: ¥{r.get('价格', '')}")

    st.write(f"距最近支撑: {data.get('距最近支撑', '')} | 距最近压力: {data.get('距最近压力', '')}")


def _render_stop_levels(data: dict):
    if "错误" in data:
        st.warning(data["错误"])
        return

    sl = data.get("止损", {})
    tp = data.get("止盈", {})

    col1, col2, col3 = st.columns(3)
    col1.metric("建议止损", f"¥{sl.get('建议止损', '')}")
    col2.metric("第一止盈目标", f"¥{tp.get('第一目标', '')}")
    col3.metric("盈亏比", f"{data.get('盈亏比', 0)}")

    with st.expander("详细止损止盈方案"):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**止损方案**")
            for k, v in sl.items():
                st.write(f"- {k}: ¥{v}" if isinstance(v, (int, float)) else f"- {k}: {v}")
        with c2:
            st.markdown("**止盈方案**")
            for k, v in tp.items():
                st.write(f"- {k}: ¥{v}" if isinstance(v, (int, float)) else f"- {k}: {v}")


def _render_lhb(data: dict):
    if not data.get("近期上榜", False):
        st.info(f"📋 {data.get('状态', '近期无龙虎榜记录')}")
        return

    col1, col2, col3 = st.columns(3)
    col1.metric("最近上榜", data.get("最近上榜日期", ""))
    col2.metric("净买入", format_large_number(data.get("净买入金额", 0)))
    col3.metric("机构参与", "是" if data.get("是否有机构参与") else "否")

    buy_seats = data.get("买入席位", [])
    sell_seats = data.get("卖出席位", [])

    if buy_seats:
        st.markdown("**买入席位**")
        buy_df = pd.DataFrame(buy_seats)
        st.dataframe(buy_df, use_container_width=True)

    if sell_seats:
        st.markdown("**卖出席位**")
        sell_df = pd.DataFrame(sell_seats)
        st.dataframe(sell_df, use_container_width=True)


def _render_limit_up(data: dict):
    direction = data.get("方向", "")
    st.markdown(f"**{'🔴 涨停' if direction == '涨停' else '🟢 跌停'}封单信息**")

    if data.get("说明"):
        st.info(data["说明"])
        return

    cols = st.columns(4)
    cols[0].metric("封板资金", format_large_number(data.get("封板资金", 0)))
    cols[1].metric("首次封板", str(data.get("首次封板时间", "")))
    cols[2].metric("炸板次数", str(data.get("炸板次数", 0)))
    cols[3].metric("连板数", str(data.get("连板数", 0)))


def _render_industry(data: dict):
    st.write(f"**所属行业**: {data.get('所属行业', '未知')}")
    peers = data.get("同行个股", {})
    if isinstance(peers, dict):
        st.write(f"行业内排名: {peers.get('行业内排名', '未知')}")
        peer_list = peers.get("个股列表", [])
        if peer_list:
            st.dataframe(pd.DataFrame(peer_list), use_container_width=True)


def _render_news(data: dict):
    for category in ["个股新闻", "公司公告", "研报信息"]:
        items = data.get(category, [])
        if items:
            st.markdown(f"**{category}**")
            for item in items:
                if isinstance(item, dict):
                    title = item.get("标题", item.get("机构", ""))
                    time_str = item.get("发布时间", item.get("日期", ""))
                    content = item.get("内容摘要", "")
                    st.write(f"- [{time_str}] {title}")
                    if content:
                        st.caption(content[:100])
            st.markdown("---")


def _render_market_overview(data: dict):
    indices = data.get("指数行情", {})
    cols = st.columns(3)
    for i, (name, info) in enumerate(indices.items()):
        if isinstance(info, dict):
            chg = info.get("涨跌幅", 0)
            cols[i % 3].metric(
                name, f"{info.get('最新点位', '')}",
                f"{chg:+.2f}%" if isinstance(chg, (int, float)) else "",
            )

    stats = data.get("市场统计", {})
    if stats and "获取状态" not in stats:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("上涨家数", stats.get("上涨家数", ""))
        col2.metric("下跌家数", stats.get("下跌家数", ""))
        col3.metric("涨停数", stats.get("涨停数", ""))
        col4.metric("跌停数", stats.get("跌停数", ""))

    sentiment = data.get("市场情绪", "")
    if sentiment:
        st.info(f"📊 市场情绪: **{sentiment}**")


# ─── AI 分析报告 ───
def _render_analysis_report(analysis: dict):
    rec = analysis.get("recommendation", {})
    trend = rec.get("trend", "")
    action = rec.get("action", "")
    confidence = rec.get("confidence", 0)

    trend_emoji = {"看多": "🔴📈", "看空": "🟢📉", "震荡": "🟡↔️"}.get(trend, "⚪")
    action_colors = {
        "强烈买入": "🔴", "买入": "🔴", "持有": "🟡",
        "观望": "⚪", "卖出": "🟢", "强烈卖出": "🟢",
    }

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("趋势判断", f"{trend_emoji} {trend}")
    col2.metric("操作建议", f"{action_colors.get(action, '')} {action}")
    col3.metric("置信度", f"{confidence}/10")
    col4.metric("建议仓位", f"{rec.get('position_pct', 0)}%")

    st.divider()

    sl = rec.get("stop_loss", {})
    tp = rec.get("take_profit", {})
    rr = rec.get("risk_reward_ratio", 0)

    entry_txt = str(rec.get("suggested_entry", "") or "—")
    if isinstance(sl, dict):
        sl_txt = str(sl.get("suggested", "") or "—")
    else:
        sl_txt = f"¥{sl}" if sl else "—"
    if isinstance(tp, dict):
        tp_txt = str(tp.get("suggested", "") or "—")
    else:
        tp_txt = f"¥{tp}" if tp else "—"

    # 长文本不用 st.metric（窄列会省略号截断），用 markdown 自动换行
    st.markdown("**交易建议**")
    main_col, rr_col = st.columns([5, 1])
    with main_col:
        st.markdown(f"**建议入场**  \n{entry_txt}")
        st.markdown(f"**止损**  \n{sl_txt}")
        st.markdown(f"**止盈**  \n{tp_txt}")
    with rr_col:
        st.metric("盈亏比", f"{rr}")

    st.divider()

    col_bull, col_bear = st.columns(2)
    with col_bull:
        st.markdown("**📈 看多因素**")
        for factor in analysis.get("bull_factors", []):
            st.write(f"✅ {factor}")
    with col_bear:
        st.markdown("**📉 看空因素**")
        for factor in analysis.get("bear_factors", []):
            st.write(f"⚠️ {factor}")

    st.divider()

    st.markdown("**📋 各维度分析**")
    analysis_views = analysis.get("analysis", {})
    view_labels = {
        "valuation_view": "📊 估值分析",
        "technical_view": "📈 技术面",
        "capital_view": "💰 资金面",
        "lhb_view": "🏛️ 龙虎榜",
        "sentiment_view": "📰 舆情面",
        "industry_view": "🏭 行业分析",
        "key_levels_view": "📍 关键价位",
        "market_env": "🌐 大盘环境",
    }
    for key, label in view_labels.items():
        val = analysis_views.get(key, "")
        if val:
            st.write(f"**{label}**: {val}")

    st.divider()

    st.markdown("**📝 综合分析**")
    st.info(analysis.get("reasoning", ""))

    st.markdown("**⚠️ 风险提示**")
    st.warning(analysis.get("risk_warning", ""))

    warnings = analysis.get("validation_warnings", [])
    if warnings:
        st.markdown("**🔍 数据校验提醒**")
        for w in warnings:
            st.caption(f"⚠️ {w}")

    st.caption(analysis.get("disclaimer", "以上分析仅供参考，不构成投资建议。"))


# ─── 主分析流程 ───
if analyze_btn:
    try:
        symbol = validate_symbol(symbol_input)
    except ValueError as e:
        st.error(f"股票代码错误: {e}")
        st.stop()

    progress_bar = st.progress(0)
    status_text = st.empty()

    def on_progress(name, step, total):
        progress_bar.progress(step / total)
        status_text.text(f"⏳ {name}... ({step}/{total})")

    try:
        spinner_msg = "正在采集数据..." if only_data else "正在采集数据并分析..."
        with st.spinner(spinner_msg):
            if only_data:
                raw_data = fetch_all_data(
                    symbol,
                    include_market=include_market,
                    progress_callback=on_progress,
                )
                analysis = {}
            else:
                result = run_analysis(
                    symbol,
                    position_info,
                    include_market=include_market,
                    progress_callback=on_progress,
                )
                raw_data = result["raw_data"]
                analysis = result["analysis"]

        progress_bar.progress(1.0)
        status_text.text("✅ 数据采集完成！" if only_data else "✅ 分析完成！")

        realtime = raw_data.get("实时行情", {})
        kline_df = raw_data.get("_kline_df", pd.DataFrame())

        # ═══ 顶部行情概览 ═══
        st.header(f"{realtime.get('名称', '')} ({realtime.get('代码', '')})")
        if only_data:
            st.caption("当前为「仅数据采集」模式，未调用 AI。")
        src = realtime.get("_数据源")
        if src:
            st.caption(f"实时行情数据源: **{src}**")

        errs = raw_data.get("_fetch_errors") or []
        if errs:
            with st.expander(f"⚠️ 数据采集警告 ({len(errs)} 个模块异常)", expanded=True):
                for e in errs:
                    st.write(f"- {e}")

        price = realtime.get("最新价", 0)
        change_pct = realtime.get("涨跌幅", 0)

        col1, col2, col3, col4, col5, col6 = st.columns(6)
        col1.metric("最新价", f"¥{price}", f"{change_pct:+.2f}%")
        col2.metric("涨跌额", f"¥{realtime.get('涨跌额', 0):+.2f}")
        col3.metric("成交额", format_large_number(realtime.get("成交额", 0)))
        col4.metric("换手率", f"{realtime.get('换手率', 0)}%")
        col5.metric("振幅", f"{realtime.get('振幅', 0)}%")
        col6.metric("52周区间", f"{realtime.get('52周最低', 0)} - {realtime.get('52周最高', 0)}")

        st.divider()

        # ═══ K线图 ═══
        if not kline_df.empty:
            st.subheader("K 线走势")
            fig = _build_kline_chart(kline_df, realtime.get("名称", ""))
            st.plotly_chart(fig, use_container_width=True)

        # ═══ 数据维度卡片 ═══
        st.subheader("多维度数据")

        tab_names = ["盘口", "估值", "技术指标", "资金流向", "关键价位", "止损止盈", "龙虎榜", "行业", "新闻"]
        if raw_data.get("封单强度", {}).get("触发"):
            tab_names.append("封单强度")
        if raw_data.get("大盘环境"):
            tab_names.append("大盘环境")

        tabs = st.tabs(tab_names)
        tab_idx = 0

        with tabs[tab_idx]:
            _render_orderbook(raw_data.get("盘口分析", {}))
        tab_idx += 1

        with tabs[tab_idx]:
            _render_valuation(raw_data.get("估值分析", {}))
        tab_idx += 1

        with tabs[tab_idx]:
            _render_indicators(raw_data.get("技术指标", {}))
        tab_idx += 1

        with tabs[tab_idx]:
            _render_capital_flow(raw_data.get("资金流向", {}))
        tab_idx += 1

        with tabs[tab_idx]:
            _render_key_levels(raw_data.get("关键价位", {}))
        tab_idx += 1

        with tabs[tab_idx]:
            _render_stop_levels(raw_data.get("止损止盈", {}))
        tab_idx += 1

        # with tabs[tab_idx]:
        #     _render_lhb(raw_data.get("龙虎榜", {}))
        # tab_idx += 1

        # with tabs[tab_idx]:
        #     _render_industry(raw_data.get("行业对比", {}))
        # tab_idx += 1

        # with tabs[tab_idx]:
        #     _render_news(raw_data.get("新闻舆情", {}))
        # tab_idx += 1

        if raw_data.get("封单强度", {}).get("触发"):
            with tabs[tab_idx]:
                _render_limit_up(raw_data.get("封单强度", {}))
            tab_idx += 1

        if raw_data.get("大盘环境"):
            with tabs[tab_idx]:
                _render_market_overview(raw_data.get("大盘环境", {}))

        st.divider()

        # ═══ AI 分析报告（仅非「仅数据」模式） ═══
        if not only_data:
            st.subheader("🤖 AI 综合分析报告")
            if analysis.get("parse_error"):
                st.warning("LLM 输出解析异常，以下为原始回复：")
                st.text(result.get("llm_raw_response", ""))
            else:
                _render_analysis_report(analysis)

    except Exception as e:
        st.error(f"分析过程出错: {e}")
        st.exception(e)