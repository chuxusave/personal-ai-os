"""
Job Hunter Agent - HITL (Human-in-the-loop) 测试

测试人机协同流程：
1. 启动 Graph -> 运行到断点
2. 断言当前状态是 "waiting"
3. 更新 State (模拟修改话术)
4. 恢复执行
5. 断言最终节点已执行
"""
import pytest
from unittest.mock import patch, MagicMock

from langgraph.checkpoint.memory import MemorySaver

from agents.job_hunter.state import AgentState, JobAnalysisResult
from agents.job_hunter.graph import create_jd_analysis_graph_with_hitl


# =============================================================================
# 测试数据
# =============================================================================

SAMPLE_JD = """
职位：AI 应用工程师
要求：
- 熟悉 RAG 系统和 LLM 应用开发
- 有 LangChain/LangGraph 经验优先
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
        missing_skills=[],
        highlight_skills=["RAG", "LangGraph"],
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
# HITL 流程测试
# =============================================================================

class TestHITLFlow:
    """测试 Human-in-the-loop 流程"""
    
    @patch("agents.job_hunter.nodes.get_dingtalk_client")
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_graph_pauses_at_interrupt_point(
        self,
        mock_load_profile,
        mock_get_llm_client,
        mock_get_dingtalk
    ):
        """
        测试 Graph 在 send_message 节点前暂停
        """
        # Setup mocks
        mock_profile = MagicMock()
        mock_profile.model_dump.return_value = SAMPLE_USER_PROFILE
        mock_load_profile.return_value = mock_profile
        
        # Mock LLM
        high_analysis = create_mock_analysis("High", 85)
        mock_llm = MagicMock()
        
        mock_analysis_response = MagicMock()
        mock_analysis_response.content = create_mock_json_response(high_analysis)
        mock_draft_response = MagicMock()
        mock_draft_response.content = "您好！我对这个岗位很感兴趣..."
        
        mock_llm.chat.invoke.side_effect = [mock_analysis_response, mock_draft_response]
        mock_get_llm_client.return_value = mock_llm
        
        # Mock DingTalk
        mock_dingtalk = MagicMock()
        mock_get_dingtalk.return_value = mock_dingtalk
        
        # 创建带独立 checkpointer 的 graph
        checkpointer = MemorySaver()
        graph = create_jd_analysis_graph_with_hitl(checkpointer=checkpointer)
        
        config = {"configurable": {"thread_id": "test-hitl-1"}}
        initial_state: AgentState = {"jd_text": SAMPLE_JD}
        
        # 运行到断点
        for _ in graph.stream(initial_state, config, stream_mode="values"):
            pass
        
        # 获取当前状态
        state = graph.get_state(config)
        
        # 断言：流程在 send_message 节点前暂停
        assert state.next == ("send_message",), f"Expected to pause at send_message, got {state.next}"
        
        # 断言：已经生成了 draft_message
        assert "draft_message" in state.values
        assert state.values["draft_message"] != ""
        
        # 断言：钉钉通知已发送（human_review 节点已执行）
        mock_dingtalk.send_message.assert_called_once()
    
    @patch("agents.job_hunter.nodes.get_dingtalk_client")
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_update_state_and_resume(
        self,
        mock_load_profile,
        mock_get_llm_client,
        mock_get_dingtalk
    ):
        """
        测试更新 State（模拟用户修改话术）后恢复执行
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
        
        # 创建 graph
        checkpointer = MemorySaver()
        graph = create_jd_analysis_graph_with_hitl(checkpointer=checkpointer)
        
        config = {"configurable": {"thread_id": "test-hitl-2"}}
        initial_state: AgentState = {"jd_text": SAMPLE_JD}
        
        # 阶段 1: 运行到断点
        for _ in graph.stream(initial_state, config, stream_mode="values"):
            pass
        
        # 阶段 2: 模拟用户修改话术
        new_message = "这是用户修改后的话术内容！"
        graph.update_state(config, {"draft_message": new_message})
        
        # 验证 state 已更新
        updated_state = graph.get_state(config)
        assert updated_state.values["draft_message"] == new_message
        
        # 阶段 3: 恢复执行
        for _ in graph.stream(None, config, stream_mode="values"):
            pass
        
        # 阶段 4: 验证最终状态
        final_state = graph.get_state(config)
        
        # 断言：流程已完成（没有下一个节点）
        assert final_state.next == (), f"Expected empty next, got {final_state.next}"
        
        # 断言：send_result 已设置
        assert "send_result" in final_state.values
        assert final_state.values["send_result"] != ""
        
        # 断言：human_approved 为 True
        assert final_state.values.get("human_approved") is True
    
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_low_match_skips_hitl(
        self,
        mock_load_profile,
        mock_get_llm_client
    ):
        """
        测试 Low match 时跳过 HITL 流程，直接结束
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
        
        # 创建 graph
        checkpointer = MemorySaver()
        graph = create_jd_analysis_graph_with_hitl(checkpointer=checkpointer)
        
        config = {"configurable": {"thread_id": "test-hitl-low"}}
        initial_state: AgentState = {"jd_text": "Java 后端开发"}
        
        # 运行
        for _ in graph.stream(initial_state, config, stream_mode="values"):
            pass
        
        # 获取最终状态
        final_state = graph.get_state(config)
        
        # 断言：流程直接结束（没有进入 HITL 流程）
        assert final_state.next == ()
        
        # 断言：没有 draft_message 或为空
        assert final_state.values.get("draft_message", "") == ""


class TestMemorySaverPersistence:
    """测试 MemorySaver 状态持久化"""
    
    @patch("agents.job_hunter.nodes.get_dingtalk_client")
    @patch("agents.job_hunter.nodes.get_llm_client")
    @patch("agents.job_hunter.nodes.load_profile")
    def test_different_thread_ids_are_isolated(
        self,
        mock_load_profile,
        mock_get_llm_client,
        mock_get_dingtalk
    ):
        """
        测试不同 thread_id 的会话相互隔离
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
        mock_draft_response.content = "话术内容"
        
        mock_llm.chat.invoke.side_effect = [mock_analysis_response, mock_draft_response, mock_analysis_response, mock_draft_response]
        mock_get_llm_client.return_value = mock_llm
        
        mock_dingtalk = MagicMock()
        mock_get_dingtalk.return_value = mock_dingtalk
        
        # 使用同一个 checkpointer
        checkpointer = MemorySaver()
        graph = create_jd_analysis_graph_with_hitl(checkpointer=checkpointer)
        
        # 会话 1
        config1 = {"configurable": {"thread_id": "session-1"}}
        for _ in graph.stream({"jd_text": "JD 1"}, config1, stream_mode="values"):
            pass
        
        # 会话 2
        config2 = {"configurable": {"thread_id": "session-2"}}
        for _ in graph.stream({"jd_text": "JD 2"}, config2, stream_mode="values"):
            pass
        
        # 获取两个会话的状态
        state1 = graph.get_state(config1)
        state2 = graph.get_state(config2)
        
        # 断言：两个会话的 JD 不同
        assert state1.values["jd_text"] == "JD 1"
        assert state2.values["jd_text"] == "JD 2"
        
        # 更新会话 1 不影响会话 2
        graph.update_state(config1, {"draft_message": "修改后的话术 1"})
        
        state1_updated = graph.get_state(config1)
        state2_unchanged = graph.get_state(config2)
        
        assert state1_updated.values["draft_message"] == "修改后的话术 1"
        assert state2_unchanged.values["draft_message"] == "话术内容"
