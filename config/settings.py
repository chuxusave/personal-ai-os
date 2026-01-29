"""
配置管理模块 - 使用 Pydantic Settings 管理环境变量
"""
from pathlib import Path
from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"


class Settings(BaseSettings):
    """应用配置类 - 从环境变量和 .env 文件加载配置"""
    
    model_config = SettingsConfigDict(
        env_file=str(CONFIG_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # LLM 配置 (DeepSeek 兼容 OpenAI API)
    openai_api_key: Optional[str] = None  # DeepSeek API Key
    openai_base_url: str = "https://api.deepseek.com"
    
    # 钉钉配置
    dingtalk_webhook_token: Optional[str] = None
    
    # 环境配置
    env: str = "development"
    debug: bool = True
    
    @property
    def is_production(self) -> bool:
        """是否为生产环境"""
        return self.env == "production"
    
    @property
    def profile_path(self) -> Path:
        """个人简历配置文件路径"""
        return CONFIG_DIR / "profile.yaml"


@lru_cache()
def get_settings() -> Settings:
    """获取全局配置单例"""
    return Settings()


# 导出全局配置实例
settings = get_settings()
