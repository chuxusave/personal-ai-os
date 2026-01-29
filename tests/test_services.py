"""
服务层测试 - 钉钉服务
"""
import pytest
from unittest.mock import patch, MagicMock

from domain.services.dingtalk import DingTalkClient


class TestDingTalkClient:
    """测试钉钉客户端"""
    
    def test_dry_run_mode_without_token(self):
        """测试无 Token 时自动进入 dry_run 模式"""
        # 模拟无 Token 环境
        with patch("domain.services.dingtalk.settings") as mock_settings:
            mock_settings.dingtalk_webhook_token = None
            
            client = DingTalkClient(token=None)
            
            assert client.dry_run is True
    
    def test_normal_mode_with_token(self):
        """测试有 Token 时进入正常模式"""
        client = DingTalkClient(token="test_token_12345")
        
        assert client.dry_run is False
        assert "test_token_12345" in client.webhook_url
    
    def test_send_message_dry_run(self, capsys):
        """测试 dry_run 模式下发送消息"""
        with patch("domain.services.dingtalk.settings") as mock_settings:
            mock_settings.dingtalk_webhook_token = None
            
            client = DingTalkClient(token=None)
            result = client.send_message("test message")
            
            # 断言返回成功
            assert result is True
            
            # 断言打印了消息
            captured = capsys.readouterr()
            assert "test message" in captured.out
            assert "Dry-Run" in captured.out
    
    def test_send_message_with_at_all(self):
        """测试 @所有人 参数"""
        client = DingTalkClient(token="test_token")
        payload = client._build_payload("hello", "text", at_all=True)
        
        assert payload["at"]["isAtAll"] is True
    
    def test_build_payload_text(self):
        """测试构建文本消息体"""
        client = DingTalkClient(token="test_token")
        payload = client._build_payload("hello world", "text", False)
        
        assert payload["msgtype"] == "text"
        assert payload["text"]["content"] == "hello world"
    
    def test_build_payload_unsupported_type(self):
        """测试不支持的消息类型"""
        client = DingTalkClient(token="test_token")
        
        with pytest.raises(ValueError, match="不支持的消息类型"):
            client._build_payload("hello", "markdown", False)
    
    @pytest.mark.asyncio
    async def test_send_message_async_dry_run(self, capsys):
        """测试异步 dry_run 模式"""
        with patch("domain.services.dingtalk.settings") as mock_settings:
            mock_settings.dingtalk_webhook_token = None
            
            client = DingTalkClient(token=None)
            result = await client.send_message_async("async test")
            
            assert result is True
            
            captured = capsys.readouterr()
            assert "async test" in captured.out


class TestDingTalkClientIntegration:
    """钉钉客户端集成测试（不发送真实请求）"""
    
    def test_client_singleton_independence(self):
        """测试客户端实例独立性"""
        client1 = DingTalkClient(token="token1")
        client2 = DingTalkClient(token="token2")
        
        # 不同实例应该有不同的 token
        assert "token1" in client1.webhook_url
        assert "token2" in client2.webhook_url
    
    def test_webhook_url_format(self):
        """测试 Webhook URL 格式"""
        client = DingTalkClient(token="my_secret_token")
        
        assert client.webhook_url.startswith("https://oapi.dingtalk.com/robot/send")
        assert "access_token=my_secret_token" in client.webhook_url
