"""主分析流程

串联数据采集 → LLM 分析 → 结果解析的完整流程。
"""

import traceback

from data.fetcher import fetch_all_data
from llm.client import chat_completion
from llm.prompts import SYSTEM_PROMPT, build_analysis_prompt
from llm.parser import parse_analysis_response


def run_analysis(
    symbol: str,
    position_info: str = "未持有",
    include_market: bool = False,
    progress_callback=None,
) -> dict:
    """执行完整的股票分析流程。"""
    base_steps = 11 + (1 if include_market else 0)
    total_steps = base_steps + 2

    def _data_progress(name, step, _):
        if progress_callback:
            progress_callback(name, step, total_steps)

    all_data = fetch_all_data(
        symbol,
        include_market=include_market,
        progress_callback=_data_progress,
    )

    if progress_callback:
        progress_callback("AI 正在分析...", base_steps + 1, total_steps)

    llm_response = ""
    analysis_result = {}

    try:
        prompt = build_analysis_prompt(all_data, position_info)
        llm_response = chat_completion(SYSTEM_PROMPT, prompt)
    except Exception as e:
        err_msg = f"LLM 调用失败: {type(e).__name__}: {e}"
        print(f"[ERROR] {err_msg}")
        traceback.print_exc()
        analysis_result = {
            "parse_error": True,
            "error_detail": err_msg,
            "recommendation": {
                "trend": "未知", "action": "观望", "confidence": 0,
                "position_pct": 0, "suggested_entry": "",
                "stop_loss": {}, "take_profit": {}, "risk_reward_ratio": 0,
            },
            "reasoning": f"LLM 分析失败: {err_msg}",
            "risk_warning": "LLM 分析未完成，请检查 API 配置和网络连接。",
            "bull_factors": [], "bear_factors": [],
            "analysis": {},
        }

    if progress_callback:
        progress_callback("解析分析结果", base_steps + 2, total_steps)

    if not analysis_result:
        try:
            analysis_result = parse_analysis_response(llm_response)
        except Exception as e:
            print(f"[ERROR] LLM 输出解析失败: {e}")
            traceback.print_exc()
            analysis_result = {"parse_error": True, "error_detail": str(e)}

    return {
        "raw_data": all_data,
        "llm_raw_response": llm_response,
        "analysis": analysis_result,
    }
