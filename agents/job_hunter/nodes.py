"""
Job Hunter Agent - 节点函数实现
"""
import json
import re
from typing import Any, Dict

from langchain_core.messages import HumanMessage, SystemMessage

from core.llm import get_llm_client
from domain.user_context import load_profile
from domain.services.dingtalk import get_dingtalk_client
from .state import AgentState, JobAnalysisResult
from .prompts import (
    ANALYSIS_SYSTEM_PROMPT,
    ANALYSIS_USER_PROMPT,
    DRAFT_SYSTEM_PROMPT,
    DRAFT_USER_PROMPT,
)


def _parse_json_response(content: str) -> dict:
    """
    从 LLM 响应中提取并解析 JSON
    """
    # 尝试从 markdown 代码块中提取
    json_match = re.search(r'```(?:json)?\s*([\s\S]*?)```', content)
    if json_match:
        json_str = json_match.group(1).strip()
    else:
        # 直接尝试解析整个内容
        json_str = content.strip()
    
    return json.loads(json_str)


def _format_user_profile(profile: dict) -> dict:
    """
    将 user_profile dict 格式化为 prompt 所需的参数
    """
    basic_info = profile.get("basic_info", {})
    skills = profile.get("skills", {})
    preferences = profile.get("preferences", {})
    
    return {
        "role": basic_info.get("role", ""),
        "experience_years": basic_info.get("experience_years", 0),
        "location": basic_info.get("location", ""),
        "summary": basic_info.get("summary", ""),
        "frontend_skills": ", ".join(skills.get("frontend", [])),
        "ai_skills": ", ".join(skills.get("ai", [])),
        "backend_skills": ", ".join(skills.get("backend", [])),
        "min_salary": preferences.get("min_salary", 0),
        "target_positions": ", ".join(preferences.get("target_positions", [])),
        "preferred_cities": ", ".join(preferences.get("preferred_cities", [])),
        "career_highlights": "\n".join(f"- {h}" for h in profile.get("career_highlights", [])),
    }


def analyze_jd_node(state: AgentState) -> Dict[str, Any]:
    """
    JD 分析节点
    
    获取 State 中的 jd_text 和 user_profile，调用 LLM 进行结构化分析。
    使用 llm.with_structured_output(JobAnalysisResult) 强制输出 JSON 结构。
    
    Args:
        state: 当前工作流状态
        
    Returns:
        dict: 包含 analysis 字段的更新
    """
    jd_text = state.get("jd_text", "")
    user_profile = state.get("user_profile")
    
    # 如果没有传入 user_profile，从配置加载
    if user_profile is None:
        profile = load_profile()
        user_profile = profile.model_dump()
    
    # 格式化 prompt 参数
    prompt_params = _format_user_profile(user_profile)
    prompt_params["jd_text"] = jd_text
    
    # 构建消息
    messages = [
        SystemMessage(content=ANALYSIS_SYSTEM_PROMPT),
        HumanMessage(content=ANALYSIS_USER_PROMPT.format(**prompt_params)),
    ]
    
    # 调用 LLM
    llm_client = get_llm_client()
    response = llm_client.chat.invoke(messages)
    
    # 解析 JSON 响应
    try:
        data = _parse_json_response(response.content)
        analysis = JobAnalysisResult(**data)
    except (json.JSONDecodeError, ValueError) as e:
        # 解析失败时返回默认 Low 匹配
        analysis = JobAnalysisResult(
            score=0,
            match_level="Low",
            match_reason=f"JSON解析失败: {str(e)}",
            missing_skills=[],
            highlight_skills=[],
        )
    
    return {
        "analysis": analysis,
        "user_profile": user_profile,
    }


def generate_draft_node(state: AgentState) -> Dict[str, Any]:
    """
    打招呼话术生成节点
    
    根据分析结果生成话术。仅当 match_level != 'Low' 时应被调用。
    
    Args:
        state: 当前工作流状态
        
    Returns:
        dict: 包含 draft_message 字段的更新
    """
    analysis = state.get("analysis")
    jd_text = state.get("jd_text", "")
    
    if analysis is None:
        return {"draft_message": ""}
    
    # 格式化 prompt 参数
    prompt_params = {
        "match_level": analysis.match_level,
        "score": analysis.score,
        "match_reason": analysis.match_reason,
        "highlight_skills": ", ".join(analysis.highlight_skills),
        "missing_skills": ", ".join(analysis.missing_skills),
        "jd_text": jd_text,
    }
    
    # 构建消息
    messages = [
        SystemMessage(content=DRAFT_SYSTEM_PROMPT),
        HumanMessage(content=DRAFT_USER_PROMPT.format(**prompt_params)),
    ]
    
    # 获取 LLM 并调用
    llm_client = get_llm_client()
    response = llm_client.chat.invoke(messages)
    
    return {
        "draft_message": response.content,
    }


def should_generate_draft(state: AgentState) -> str:
    """
    路由函数：决定是否进入 draft 节点
    
    Args:
        state: 当前工作流状态
        
    Returns:
        str: 下一个节点名称，"draft" 或 "end"
    """
    analysis = state.get("analysis")
    
    if analysis is None:
        return "end"
    
    if analysis.match_level == "Low":
        return "end"
    
    return "draft"


# =============================================================================
# Step 3: HITL 节点
# =============================================================================

def human_review_node(state: AgentState) -> Dict[str, Any]:
    """
    人工审核节点 - 通知用户有新的 JD 分析结果
    
    调用钉钉发送通知，告知用户有新消息需要确认。
    流程在此节点之后暂停，等待用户确认。
    
    Args:
        state: 当前工作流状态
        
    Returns:
        dict: 状态更新
    """
    analysis = state.get("analysis")
    draft_message = state.get("draft_message", "")
    
    # 构建通知内容
    if analysis:
        notify_content = (
            f"📊 JD 分析完成\n"
            f"-------------------\n"
            f"匹配度: {analysis.match_level} ({analysis.score}分)\n"
            f"原因: {analysis.match_reason}\n"
            f"-------------------\n"
            f"📝 生成的话术:\n{draft_message}\n"
            f"-------------------\n"
            f"请在终端确认是否发送"
        )
    else:
        notify_content = "⚠️ 分析结果为空"
    
    # 发送钉钉通知
    dingtalk = get_dingtalk_client()
    dingtalk.send_message(notify_content)
    
    return {}


def send_message_node(state: AgentState) -> Dict[str, Any]:
    """
    发送消息节点 - 实际执行发送
    
    只有用户 Approve 后才会执行。
    获取最新的 draft_message（允许用户在暂停期间修改）。
    
    Args:
        state: 当前工作流状态
        
    Returns:
        dict: 包含 send_result 的状态更新
    """
    draft_message = state.get("draft_message", "")
    
    # 模拟发送给 HR
    print(f"\n🚀 Sending message to HR:")
    print(f"{'=' * 40}")
    print(draft_message)
    print(f"{'=' * 40}")
    print("✅ 消息已发送!\n")
    
    return {
        "send_result": f"已发送: {draft_message[:50]}...",
        "human_approved": True,
    }
