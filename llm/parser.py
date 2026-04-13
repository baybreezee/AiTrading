"""LLM 输出解析器"""

import json
import re


def parse_analysis_response(response_text: str) -> dict:
    """解析 LLM 的分析响应。"""
    json_str = _extract_json(response_text)

    if not json_str:
        return {
            "parse_error": True,
            "raw_response": response_text,
            "message": "无法从 LLM 回复中提取 JSON",
        }

    try:
        result = json.loads(json_str)
    except json.JSONDecodeError as e:
        return {
            "parse_error": True,
            "raw_response": response_text,
            "message": f"JSON 解析失败: {e}",
        }

    errors = _validate_result(result)
    if errors:
        result["validation_warnings"] = errors

    return result


def _extract_json(text: str) -> str | None:
    """从文本中提取 JSON 字符串。"""
    code_block = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if code_block:
        return code_block.group(1).strip()

    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        return brace_match.group(0).strip()

    return None


def _validate_result(result: dict) -> list[str]:
    """对 LLM 输出做合理性校验。"""
    warnings = []

    rec = result.get("recommendation", {})

    confidence = rec.get("confidence", 0)
    if not isinstance(confidence, (int, float)) or confidence < 1 or confidence > 10:
        warnings.append(f"置信度 {confidence} 不在 1-10 范围内")

    position_pct = rec.get("position_pct", 0)
    if not isinstance(position_pct, (int, float)) or position_pct < 0 or position_pct > 100:
        warnings.append(f"仓位建议 {position_pct}% 不在 0-100 范围内")

    stop_loss = rec.get("stop_loss", {})
    take_profit = rec.get("take_profit", {})
    if isinstance(stop_loss, dict) and isinstance(take_profit, dict):
        sl = stop_loss.get("aggressive", 0) or 0
        tp = take_profit.get("target_1", 0) or 0
        if isinstance(sl, (int, float)) and isinstance(tp, (int, float)):
            if sl > 0 and tp > 0 and sl >= tp:
                warnings.append("止损价不应高于止盈价")

    trend = rec.get("trend", "")
    valid_trends = ["看多", "看空", "震荡"]
    if trend not in valid_trends:
        warnings.append(f"趋势判断 '{trend}' 不在预期选项中")

    action = rec.get("action", "")
    valid_actions = ["强烈买入", "买入", "持有", "观望", "卖出", "强烈卖出"]
    if action not in valid_actions:
        warnings.append(f"操作建议 '{action}' 不在预期选项中")

    rr = rec.get("risk_reward_ratio", 0)
    if isinstance(rr, (int, float)) and rr < 0:
        warnings.append("盈亏比不应为负数")

    return warnings
