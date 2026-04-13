"""LLM API 调用封装

统一使用 OpenAI 兼容接口，支持 GPT-4o / DeepSeek / 其他兼容模型。
"""

from openai import OpenAI
from config.settings import settings


def get_llm_client() -> OpenAI:
    """创建 LLM 客户端实例。"""
    return OpenAI(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
    )


def chat_completion(
    system_prompt: str,
    user_prompt: str,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> str:
    """调用 LLM 获取回复。

    Args:
        system_prompt: 系统提示词
        user_prompt: 用户输入
        temperature: 采样温度，默认使用配置值
        max_tokens: 最大 token 数，默认使用配置值

    Returns:
        LLM 回复文本
    """
    client = get_llm_client()

    response = client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature or settings.llm_temperature,
        max_tokens=max_tokens or settings.llm_max_tokens,
        timeout=120,
    )

    return response.choices[0].message.content
