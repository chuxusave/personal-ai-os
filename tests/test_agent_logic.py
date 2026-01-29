"""
Job Hunter Agent - 逻辑测试

使用 Mock 测试图的流转逻辑，不消耗真实 Token。
"""
import pytest
from unittest.mock import patch, MagicMock

from agents.job_hunter.state import AgentState, JobAnalysisResult
from agents.job_hunter.graph import create_jd_analysis_graph
from agents.job_hunter.nodes import should_generate_draft


# =============================================================================
# 测试数据
# =============================================================================

SAMPLE_JD_LOW = """
职位：Java 后端开发工程师
要求：
- 5年以上 Java 开发经验
- 精通 Spring Boot、MyBatis
- 熟悉微服务架构
薪资：15-20K
"""

SAMPLE_JD_HIGH = """
职位：AI 应用工程师
要求：
- 熟悉 RAG 系统和 LLM 应用开发
- 有 LangChain/LangGraph 经验优先
- 具备前端开发能力（React/Vue）
薪资：30-50K
地点：杭州
"""

SAMPLE_USER_PROFILE = {
    "basic_info": {
        "role": "AI Engineer",
        "experience_years": 8,
        "location": "Hangzhou",
        "summary": "8年开发经验，1.5年AI/RAG/Agent"
    },
    "skills": {
        "frontend": ["React", "Vue"],
        "ai": ["RAG", "LangGraph", "Agent Development"],
        "backend": ["Python", "FastAPI"]
    },
    "preferences": {
        "min_salary": 25000,
        "target_positions": ["AI Engineer"],
        "preferred_cities": ["Hangzhou", "Remote"]
    },
    "career_highlights": ["RAG 系统开发", "Agent 开发"]
}


def create_mock_analysis(match_level: str, score: int) -> JobAnalysisResult:
    """创建 Mock 分析结果"""
    return JobAnalysisResult(
        score=score,
        match_level=match_level,
        match_reason=f"Mock analysis with {match_level} match",
        missing_skills=["Mock skill"] if match_level == "Low" else [],
        highlight_skills=["RAG", "LangGraph"] if match_level != "Low" else [],
    )


def create_mock_json_response(analysis: JobAnalysisResult) -> str:
    """创建 Mock 的 JSON 响应字符串"""
    import json
    return json.dumps({
        "score": analysis.score,
        "match_level": analysis.match_level,
        "match_reason": analysis.match_reason,
        "missing_skills": analysis.missing_skills,
        "highlight_skills": analysis.highlight_skills,
    })


# =============================================================================
# 路由函数测试
# =============================================================================

class TestShouldGenerateDraft:
    """测试路由函数 should_generate_draft"""
    
    def test_returns_end_when_analysis_is_none(self):
        """当 analysis 为空时，返回 end"""
        state: AgentState = {"jd_text": "test", "analysis": None}
        assert should_generate_draft(state) == "end"
    
    def test_returns_end_when_match_level_is_low(self):
        """当 match_level 为 Low 时，返回 end"""
        analysis = create_mock_analysis("Low", 30)
        state: AgentState = {"jd_text": "test", "analysis": analysis}
        assert should_generate_draft(state) == "end"
    
    def test_returns_draft_when_match_level_is_medium(self):
        """当 match_level 为 Medium 时，返回 draft"""
        analysis = create_mock_analysis("Medium", 55)
        state: AgentState = {"jd_text": "test", "analysis": analysis}
        assert should_generate_draft(state) == "draft"
    
    def test_returns_draft_when_match_level_is_high(self):
        """当 match_level 为 High 时，返回 draft"""
        analysis = create_mock_analysis("High", 85)
        state: AgentState = {"jd_text": "test", "analysis": analysis}
        assert should_generate_draft(state) == "draft"


# =============================================================================
# 图流转测试（Mock LLM）
# =============================================================================

class TestGraphFlow:
    """测试图的流转逻辑"""
    
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_low_match_skips_draft(self, mock_load_profile, mock_get_llm_client):
        """
        Test Case 1 (Low Match):
        模拟 LLM 返回 Low 评分 -> 断言 draft_message 为空（流程提前结束）
        """
        # Setup mock profile
        mock_profile = MagicMock()
        mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
        mock_load_profile.return_value = mock_profile
        
        # Setup mock LLM - 返回 Low 匹配的 JSON
        low_analysis = create_mock_analysis("Low", 25)
        mock_llm = MagicMock()
        mock_response = MagicMock()
        mock_response.content = create_mock_json_response(low_analysis)
        mock_llm.chat.invoke.return_value = mock_response
        mock_get_llm_client.return_value = mock_llm
        
        # 创建新的 graph 实例
        graph = create_jd_analysis_graph()
        
        # 执行
        initial_state: AgentState = {
            "jd_text": SAMPLE_JD_LOW,
        }
        result = graph.invoke(initial_state)
        
        # 断言
        assert result["analysis"] is not None
        assert result["analysis"].match_level == "Low"
        # draft_message 应该为空或不存在（流程在 analyze 后直接结束）
        assert result.get("draft_message", "") == ""
        
        # analyze 节点调用了一次 invoke，draft 节点没执行
        assert mock_llm.chat.invoke.call_count == 1
    
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_high_match_generates_draft(self, mock_load_profile, mock_get_llm_client):
        """
        Test Case 2 (High Match):
        模拟 LLM 返回 High 评分 -> 断言 draft_message 被生成
        """
        # Setup mock profile
        mock_profile = MagicMock()
        mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
        mock_load_profile.return_value = mock_profile
        
        # Setup mock LLM
        high_analysis = create_mock_analysis("High", 85)
        mock_llm = MagicMock()
        
        # 第一次调用返回分析 JSON，第二次调用返回话术
        mock_analysis_response = MagicMock()
        mock_analysis_response.content = create_mock_json_response(high_analysis)
        
        mock_draft_response = MagicMock()
        mock_draft_response.content = "您好！看到贵司的 AI 工程师岗位，与我的 RAG/Agent 开发经验高度匹配！"
        
        mock_llm.chat.invoke.side_effect = [mock_analysis_response, mock_draft_response]
        mock_get_llm_client.return_value = mock_llm
        
        # 创建新的 graph 实例
        graph = create_jd_analysis_graph()
        
        # 执行
        initial_state: AgentState = {
            "jd_text": SAMPLE_JD_HIGH,
        }
        result = graph.invoke(initial_state)
        
        # 断言
        assert result["analysis"] is not None
        assert result["analysis"].match_level == "High"
        assert result["draft_message"] != ""
        assert "RAG" in result["draft_message"] or "AI" in result["draft_message"]
        
        # 验证两个 LLM 调用都发生了
        assert mock_llm.chat.invoke.call_count == 2
    
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_medium_match_generates_draft(self, mock_load_profile, mock_get_llm_client):
        """
        Test Case 3 (Medium Match):
        模拟 LLM 返回 Medium 评分 -> 断言 draft_message 也被生成
        """
        # Setup mock profile
        mock_profile = MagicMock()
        mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
        mock_load_profile.return_value = mock_profile
        
        # Setup mock LLM
        medium_analysis = create_mock_analysis("Medium", 55)
        mock_llm = MagicMock()
        
        mock_analysis_response = MagicMock()
        mock_analysis_response.content = create_mock_json_response(medium_analysis)
        
        mock_draft_response = MagicMock()
        mock_draft_response.content = "您好！虽然部分技能还在积累，但我的学习能力很强..."
        
        mock_llm.chat.invoke.side_effect = [mock_analysis_response, mock_draft_response]
        mock_get_llm_client.return_value = mock_llm
        
        # 创建新的 graph 实例
        graph = create_jd_analysis_graph()
        
        # 执行
        initial_state: AgentState = {
            "jd_text": "Some JD text",
        }
        result = graph.invoke(initial_state)
        
        # 断言
        assert result["analysis"].match_level == "Medium"
        assert result["draft_message"] != ""


# =============================================================================
# JobAnalysisResult 模型测试
# =============================================================================

class TestJobAnalysisResult:
    """测试 JobAnalysisResult Pydantic 模型"""
    
    def test_valid_model_creation(self):
        """测试正常创建模型"""
        result = JobAnalysisResult(
            score=75,
            match_level="High",
            match_reason="技能匹配度高",
            missing_skills=["Kubernetes"],
            highlight_skills=["RAG", "LangGraph"],
        )
        assert result.score == 75
        assert result.match_level == "High"
    
    def test_score_validation_min(self):
        """测试 score 最小值验证"""
        with pytest.raises(ValueError):
            JobAnalysisResult(
                score=-1,  # 无效：小于 0
                match_level="Low",
                match_reason="test",
            )
    
    def test_score_validation_max(self):
        """测试 score 最大值验证"""
        with pytest.raises(ValueError):
            JobAnalysisResult(
                score=101,  # 无效：大于 100
                match_level="High",
                match_reason="test",
            )
    
    def test_match_level_literal_validation(self):
        """测试 match_level 只能是 Low/Medium/High"""
        with pytest.raises(ValueError):
            JobAnalysisResult(
                score=50,
                match_level="Invalid",  # 无效的 match_level
                match_reason="test",
            )
    
    def test_default_lists(self):
        """测试默认空列表"""
        result = JobAnalysisResult(
            score=50,
            match_level="Medium",
            match_reason="test",
        )
        assert result.missing_skills == []
        assert result.highlight_skills == []
