"""
LLM Client 模块 - 提供统一的 LLM 调用接口

默认使用 DeepSeek API（兼容 OpenAI 接口）
"""
from typing import Optional

from langchain_openai import ChatOpenAI

from config.settings import settings

# DeepSeek 默认模型
DEFAULT_MODEL = "deepseek-chat"


class LLMClient:
    """
    LLM 客户端单例
    
    提供统一的 LLM 调用接口，使用 DeepSeek API
    """
    
    _instance: Optional["LLMClient"] = None
    
    def __new__(cls) -> "LLMClient":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        self._chat_model: Optional[ChatOpenAI] = None
        self._initialized = True
    
    @property
    def chat(self) -> ChatOpenAI:
        """获取 ChatOpenAI 实例"""
        if self._chat_model is None:
            if not settings.openai_api_key:
                raise ValueError("未配置 OPENAI_API_KEY")
            
            self._chat_model = ChatOpenAI(
                api_key=settings.openai_api_key,
                base_url=settings.openai_base_url,
                model=DEFAULT_MODEL,
                temperature=0.7,
                timeout=120,  # 120秒超时
            )
        return self._chat_model
    
    def create_chat_model(
        self, 
        model: str = DEFAULT_MODEL,
        temperature: float = 0.7,
        **kwargs
    ) -> ChatOpenAI:
        """
        创建自定义配置的 Chat 模型
        
        Args:
            model: 模型名称
            temperature: 温度参数
            **kwargs: 其他 ChatOpenAI 参数
            
        Returns:
            ChatOpenAI: 配置好的模型实例
        """
        if not settings.openai_api_key:
            raise ValueError("未配置 OPENAI_API_KEY")
        
        return ChatOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            model=model,
            temperature=temperature,
            timeout=120,  # 120秒超时
            **kwargs
        )


def get_llm_client() -> LLMClient:
    """获取 LLM 客户端单例"""
    return LLMClient()
