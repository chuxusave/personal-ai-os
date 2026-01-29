"""
Job Hunter Agent API 测试

使用 TestClient 模拟完整的 HITL 流程
"""
import json
import pytest
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient

from interfaces.server.main import app
from agents.job_hunter.state import JobAnalysisResult


# =============================================================================
# 测试数据
# =============================================================================

SAMPLE_JD_HIGH = """
职位：AI 应用工程师
要求：熟悉 RAG 系统和 LLM 应用开发
薪资：30-50K
地点：杭州
"""

SAMPLE_USER_PROFILE = {
    "basic_info": {
        "role": "AI Engineer",
        "experience_years": 8,
        "location": "Hangzhou",
        "summary": "8年开发经验"
    },
    "skills": {
        "frontend": ["React"],
        "ai": ["RAG", "LangGraph"],
        "backend": ["Python"]
    },
    "preferences": {
        "min_salary": 25000,
        "target_positions": ["AI Engineer"],
        "preferred_cities": ["Hangzhou"]
    },
    "career_highlights": ["RAG 系统开发"]
}


def create_mock_analysis(match_level: str, score: int) -> JobAnalysisResult:
    """创建 Mock 分析结果"""
    return JobAnalysisResult(
        score=score,
        match_level=match_level,
        match_reason=f"Mock: {match_level} match",
        missing_skills=[],
        highlight_skills=["RAG", "LangGraph"],
    )


def create_mock_json_response(analysis: JobAnalysisResult) -> str:
    """创建 Mock 的 JSON 响应"""
    return json.dumps({
        "score": analysis.score,
        "match_level": analysis.match_level,
        "match_reason": analysis.match_reason,
        "missing_skills": analysis.missing_skills,
        "highlight_skills": analysis.highlight_skills,
    })


# =============================================================================
# 基础 API 测试
# =============================================================================

class TestBasicAPI:
    """测试基础 API 端点"""
    
    def setup_method(self):
        """每个测试方法前创建 client"""
        self.client = TestClient(app)
    
    def test_root_endpoint(self):
        """测试根路径"""
        response = self.client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Personal AI OS"
        assert data["status"] == "running"
    
    def test_health_check(self):
        """测试健康检查"""
        response = self.client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


# =============================================================================
# Job Hunter API 测试
# =============================================================================

class TestJobHuntAnalyzeAPI:
    """测试 /api/v1/agent/job-hunt/analyze 端点"""
    
    def setup_method(self):
        self.client = TestClient(app)
    
    @patch("agents.job_hunter.nodes.get_dingtalk_client")
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_analyze_high_match_returns_waiting(
        self,
        mock_load_profile,
        mock_get_llm_client,
        mock_get_dingtalk
    ):
        """
        测试高匹配度 JD 分析返回 waiting_for_user 状态
        """
        # Setup mocks
        mock_profile = MagicMock()
        mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
        mock_load_profile.return_value = mock_profile
        
        high_analysis = create_mock_analysis("High", 85)
        mock_llm = MagicMock()
        
        mock_analysis_response = MagicMock()
        mock_analysis_response.content = create_mock_json_response(high_analysis)
        mock_draft_response = MagicMock()
        mock_draft_response.content = "您好！我对这个岗位很感兴趣..."
        
        mock_llm.chat.invoke.side_effect = [mock_analysis_response, mock_draft_response]
        mock_get_llm_client.return_value = mock_llm
        
        mock_dingtalk = MagicMock()
        mock_get_dingtalk.return_value = mock_dingtalk
        
        # 发送请求
        response = self.client.post(
            "/api/v1/agent/job-hunt/analyze",
            json={"jd_text": SAMPLE_JD_HIGH, "thread_id": "test-api-1"}
        )
        
        # 断言
        assert response.status_code == 200
        data = response.json()
        assert data["thread_id"] == "test-api-1"
        assert data["status"] == "waiting_for_user"
        assert data["analysis"] is not None
        assert data["analysis"]["match_level"] == "High"
        assert data["draft_message"] is not None
    
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_analyze_low_match_returns_completed(
        self,
        mock_load_profile,
        mock_get_llm_client
    ):
        """
        测试低匹配度 JD 分析直接返回 completed 状态
        """
        # Setup mocks
        mock_profile = MagicMock()
        mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
        mock_load_profile.return_value = mock_profile
        
        low_analysis = create_mock_analysis("Low", 25)
        mock_llm = MagicMock()
        mock_response = MagicMock()
        mock_response.content = create_mock_json_response(low_analysis)
        mock_llm.chat.invoke.return_value = mock_response
        mock_get_llm_client.return_value = mock_llm
        
        # 发送请求
        response = self.client.post(
            "/api/v1/agent/job-hunt/analyze",
            json={"jd_text": "Java 后端开发", "thread_id": "test-api-low"}
        )
        
        # 断言
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"
        assert data["analysis"]["match_level"] == "Low"
        # Low match 不生成 draft_message
        assert data["draft_message"] is None or data["draft_message"] == ""
    
    def test_analyze_auto_generate_thread_id(self):
        """测试不传 thread_id 时自动生成"""
        with patch("agents.job_hunter.nodes.get_llm_client") as mock_llm_client, \
             patch("agents.job_hunter.nodes.load_profile") as mock_load_profile:
            
            mock_profile = MagicMock()
            mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
            mock_load_profile.return_value = mock_profile
            
            low_analysis = create_mock_analysis("Low", 20)
            mock_llm = MagicMock()
            mock_response = MagicMock()
            mock_response.content = create_mock_json_response(low_analysis)
            mock_llm.chat.invoke.return_value = mock_response
            mock_llm_client.return_value = mock_llm
            
            response = self.client.post(
                "/api/v1/agent/job-hunt/analyze",
                json={"jd_text": "测试 JD"}  # 不传 thread_id
            )
            
            assert response.status_code == 200
            data = response.json()
            # 应该自动生成 UUID 格式的 thread_id
            assert data["thread_id"] is not None
            assert len(data["thread_id"]) == 36  # UUID 格式


class TestJobHuntActionAPI:
    """测试 /api/v1/agent/job-hunt/action 端点"""
    
    def setup_method(self):
        self.client = TestClient(app)
    
    @patch("agents.job_hunter.nodes.get_dingtalk_client")
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_full_flow_approve(
        self,
        mock_load_profile,
        mock_get_llm_client,
        mock_get_dingtalk
    ):
        """
        测试完整流程：analyze -> action(approve)
        """
        # Setup mocks
        mock_profile = MagicMock()
        mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
        mock_load_profile.return_value = mock_profile
        
        high_analysis = create_mock_analysis("High", 85)
        mock_llm = MagicMock()
        
        mock_analysis_response = MagicMock()
        mock_analysis_response.content = create_mock_json_response(high_analysis)
        mock_draft_response = MagicMock()
        mock_draft_response.content = "原始话术内容"
        
        mock_llm.chat.invoke.side_effect = [mock_analysis_response, mock_draft_response]
        mock_get_llm_client.return_value = mock_llm
        
        mock_dingtalk = MagicMock()
        mock_get_dingtalk.return_value = mock_dingtalk
        
        thread_id = "test-full-flow-1"
        
        # Step 1: 分析 JD
        analyze_response = self.client.post(
            "/api/v1/agent/job-hunt/analyze",
            json={"jd_text": SAMPLE_JD_HIGH, "thread_id": thread_id}
        )
        assert analyze_response.status_code == 200
        assert analyze_response.json()["status"] == "waiting_for_user"
        
        # Step 2: 批准发送
        action_response = self.client.post(
            "/api/v1/agent/job-hunt/action",
            json={"thread_id": thread_id, "action": "approve"}
        )
        assert action_response.status_code == 200
        data = action_response.json()
        assert data["status"] == "completed"
        assert data["send_result"] is not None
    
    @patch("agents.job_hunter.nodes.get_dingtalk_client")
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_full_flow_edit(
        self,
        mock_load_profile,
        mock_get_llm_client,
        mock_get_dingtalk
    ):
        """
        测试完整流程：analyze -> action(edit)
        """
        # Setup mocks
        mock_profile = MagicMock()
        mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
        mock_load_profile.return_value = mock_profile
        
        high_analysis = create_mock_analysis("High", 85)
        mock_llm = MagicMock()
        
        mock_analysis_response = MagicMock()
        mock_analysis_response.content = create_mock_json_response(high_analysis)
        mock_draft_response = MagicMock()
        mock_draft_response.content = "原始话术"
        
        mock_llm.chat.invoke.side_effect = [mock_analysis_response, mock_draft_response]
        mock_get_llm_client.return_value = mock_llm
        
        mock_dingtalk = MagicMock()
        mock_get_dingtalk.return_value = mock_dingtalk
        
        thread_id = "test-full-flow-edit"
        
        # Step 1: 分析 JD
        self.client.post(
            "/api/v1/agent/job-hunt/analyze",
            json={"jd_text": SAMPLE_JD_HIGH, "thread_id": thread_id}
        )
        
        # Step 2: 编辑后发送
        new_message = "这是我修改后的话术内容"
        action_response = self.client.post(
            "/api/v1/agent/job-hunt/action",
            json={
                "thread_id": thread_id,
                "action": "edit",
                "feedback": new_message
            }
        )
        assert action_response.status_code == 200
        data = action_response.json()
        assert data["status"] == "completed"
    
    def test_action_reject(self):
        """测试 reject 操作"""
        response = self.client.post(
            "/api/v1/agent/job-hunt/action",
            json={"thread_id": "any-thread", "action": "reject"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"
    
    def test_action_edit_without_feedback(self):
        """测试 edit 操作缺少 feedback 字段"""
        # 需要先创建一个会话
        with patch("agents.job_hunter.nodes.get_llm_client") as mock_llm_client, \
             patch("agents.job_hunter.nodes.load_profile") as mock_load_profile, \
             patch("agents.job_hunter.nodes.get_dingtalk_client") as mock_dingtalk:
            
            mock_profile = MagicMock()
            mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
            mock_load_profile.return_value = mock_profile
            
            high_analysis = create_mock_analysis("High", 85)
            mock_llm = MagicMock()
            mock_analysis_response = MagicMock()
            mock_analysis_response.content = create_mock_json_response(high_analysis)
            mock_draft_response = MagicMock()
            mock_draft_response.content = "话术"
            mock_llm.chat.invoke.side_effect = [mock_analysis_response, mock_draft_response]
            mock_llm_client.return_value = mock_llm
            mock_dingtalk.return_value = MagicMock()
            
            thread_id = "test-edit-no-feedback"
            self.client.post(
                "/api/v1/agent/job-hunt/analyze",
                json={"jd_text": SAMPLE_JD_HIGH, "thread_id": thread_id}
            )
        
        # 发送 edit 但不带 feedback
        response = self.client.post(
            "/api/v1/agent/job-hunt/action",
            json={"thread_id": thread_id, "action": "edit"}  # 缺少 feedback
        )
        assert response.status_code == 400


class TestJobHuntStatusAPI:
    """测试 /api/v1/agent/job-hunt/status/{thread_id} 端点"""
    
    def setup_method(self):
        self.client = TestClient(app)
    
    @patch("agents.job_hunter.nodes.get_dingtalk_client")
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_get_status_after_analyze(
        self,
        mock_load_profile,
        mock_get_llm_client,
        mock_get_dingtalk
    ):
        """测试分析后查询状态"""
        # Setup mocks
        mock_profile = MagicMock()
        mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
        mock_load_profile.return_value = mock_profile
        
        high_analysis = create_mock_analysis("High", 85)
        mock_llm = MagicMock()
        mock_analysis_response = MagicMock()
        mock_analysis_response.content = create_mock_json_response(high_analysis)
        mock_draft_response = MagicMock()
        mock_draft_response.content = "话术内容"
        mock_llm.chat.invoke.side_effect = [mock_analysis_response, mock_draft_response]
        mock_get_llm_client.return_value = mock_llm
        mock_get_dingtalk.return_value = MagicMock()
        
        thread_id = "test-status-1"
        
        # 先分析
        self.client.post(
            "/api/v1/agent/job-hunt/analyze",
            json={"jd_text": SAMPLE_JD_HIGH, "thread_id": thread_id}
        )
        
        # 查询状态
        response = self.client.get(f"/api/v1/agent/job-hunt/status/{thread_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["thread_id"] == thread_id
        assert data["status"] == "waiting_for_user"
