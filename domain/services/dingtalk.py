"""
钉钉通知服务 - 支持 Mock/Dry-Run 模式
"""
from typing import Optional

import httpx

from config.settings import settings


class DingTalkClient:
    """
    钉钉机器人客户端
    
    特性:
    - 自动检测 Token，无 Token 时进入 dry_run 模式
    - dry_run 模式下仅打印消息，不发送 HTTP 请求
    """
    
    WEBHOOK_BASE_URL = "https://oapi.dingtalk.com/robot/send"
    
    def __init__(self, token: Optional[str] = None):
        """
        初始化钉钉客户端
        
        Args:
            token: 钉钉机器人 Webhook Token，为空时自动进入 dry_run 模式
        """
        self._token = token or settings.dingtalk_webhook_token
        self.dry_run = not bool(self._token)
        
        if self.dry_run:
            print("[DingTalk] 未配置 Token，已进入 Dry-Run 模式")
    
    @property
    def webhook_url(self) -> str:
        """获取完整的 Webhook URL"""
        return f"{self.WEBHOOK_BASE_URL}?access_token={self._token}"
    
    def send_message(
        self, 
        content: str, 
        msg_type: str = "text",
        at_all: bool = False
    ) -> bool:
        """
        发送钉钉消息
        
        Args:
            content: 消息内容
            msg_type: 消息类型，目前支持 "text"
            at_all: 是否 @所有人
            
        Returns:
            bool: 发送是否成功
        """
        if self.dry_run:
            print(f"[DingTalk Dry-Run] 消息内容: {content}")
            return True
        
        payload = self._build_payload(content, msg_type, at_all)
        
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(self.webhook_url, json=payload)
                result = response.json()
                
                if result.get("errcode") == 0:
                    return True
                else:
                    print(f"[DingTalk] 发送失败: {result.get('errmsg')}")
                    return False
                    
        except httpx.HTTPError as e:
            print(f"[DingTalk] HTTP 请求异常: {e}")
            return False
    
    async def send_message_async(
        self, 
        content: str, 
        msg_type: str = "text",
        at_all: bool = False
    ) -> bool:
        """
        异步发送钉钉消息
        
        Args:
            content: 消息内容
            msg_type: 消息类型，目前支持 "text"
            at_all: 是否 @所有人
            
        Returns:
            bool: 发送是否成功
        """
        if self.dry_run:
            print(f"[DingTalk Dry-Run] 消息内容: {content}")
            return True
        
        payload = self._build_payload(content, msg_type, at_all)
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(self.webhook_url, json=payload)
                result = response.json()
                
                if result.get("errcode") == 0:
                    return True
                else:
                    print(f"[DingTalk] 发送失败: {result.get('errmsg')}")
                    return False
                    
        except httpx.HTTPError as e:
            print(f"[DingTalk] HTTP 请求异常: {e}")
            return False
    
    def _build_payload(
        self, 
        content: str, 
        msg_type: str, 
        at_all: bool
    ) -> dict:
        """构建消息体"""
        if msg_type == "text":
            return {
                "msgtype": "text",
                "text": {"content": content},
                "at": {"isAtAll": at_all}
            }
        else:
            raise ValueError(f"不支持的消息类型: {msg_type}")


# 全局钉钉客户端（延迟初始化）
_dingtalk_client: Optional[DingTalkClient] = None


def get_dingtalk_client() -> DingTalkClient:
    """获取钉钉客户端单例"""
    global _dingtalk_client
    if _dingtalk_client is None:
        _dingtalk_client = DingTalkClient()
    return _dingtalk_client
