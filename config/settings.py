from pydantic_settings import BaseSettings
from pydantic import Field
from pathlib import Path


class Settings(BaseSettings):
    llm_api_key: str = Field(default="", description="LLM API Key")
    llm_base_url: str = Field(
        default="https://api.openai.com/v1", description="LLM API Base URL"
    )
    llm_model: str = Field(default="gpt-4o", description="LLM Model Name")

    llm_temperature: float = Field(default=0.3, description="LLM 采样温度，越低越确定")
    llm_max_tokens: int = Field(default=4096, description="LLM 最大输出 token")

    kline_days: int = Field(default=120, description="K线数据天数")
    news_days: int = Field(default=3, description="新闻采集天数")

    model_config = {
        "env_file": str(Path(__file__).resolve().parent.parent / ".env"),
        "env_file_encoding": "utf-8",
    }


settings = Settings()
