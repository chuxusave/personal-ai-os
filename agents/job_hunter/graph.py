"""
Job Hunter Agent - Graph 定义

Step 2: JD 分析工作流
- analyze: 分析 JD 与用户简历的匹配度
- draft: 生成打招呼话术（仅 High/Medium 时执行）

Step 3: 添加 HITL 支持
- human_review: 通知用户审核
- send_message: 用户确认后发送
"""
from typing import Optional

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from .state import AgentState
from .nodes import (
    analyze_jd_node,
    generate_draft_node,
    should_generate_draft,
    human_review_node,
    send_message_node,
)


# =============================================================================
# Step 3: HITL 工作流及 Checkpointer
# =============================================================================

# 全局 MemorySaver 实例 (MVP 阶段用内存存储)
memory = MemorySaver()


def create_jd_analysis_graph_with_hitl(checkpointer: Optional[MemorySaver] = None):
    """
    创建支持 HITL 的 JD 分析工作流
    
    流程:
    1. analyze: 调用 LLM 分析 JD
    2. 路由决策:
       - 如果 match_level == 'Low' -> END
       - 如果 match_level 是 High/Medium -> draft
    3. draft: 生成打招呼话术
    4. human_review: 通知用户审核
    5. send_message: 用户确认后发送 (在此节点前暂停)
    
    Args:
        checkpointer: 状态持久化器，默认使用全局 memory
        
    Returns:
        CompiledGraph: 编译后的图
    """
    # 创建图
    workflow = StateGraph(AgentState)
    
    # 添加节点
    workflow.add_node("analyze", analyze_jd_node)
    workflow.add_node("draft", generate_draft_node)
    workflow.add_node("human_review", human_review_node)
    workflow.add_node("send_message", send_message_node)
    
    # 设置入口
    workflow.set_entry_point("analyze")
    
    # 添加条件边：analyze 之后根据 match_level 决定是否生成话术
    workflow.add_conditional_edges(
        "analyze",
        should_generate_draft,
        {
            "draft": "draft",
            "end": END,
        }
    )
    
    # draft -> human_review -> send_message -> END
    workflow.add_edge("draft", "human_review")
    workflow.add_edge("human_review", "send_message")
    workflow.add_edge("send_message", END)
    
    # 编译：在 send_message 节点之前暂停，等待用户确认
    return workflow.compile(
        checkpointer=checkpointer or memory,
        interrupt_before=["send_message"]
    )


# 暴露带 HITL 的 graph 实例
graph = create_jd_analysis_graph_with_hitl()


# =============================================================================
# Step 2: 原版工作流（保留兼容）
# =============================================================================

def create_jd_analysis_graph():
    """
    创建 JD 分析工作流（不带 HITL，用于测试）
    
    Returns:
        CompiledGraph: 编译后的图
    """
    workflow = StateGraph(AgentState)
    
    workflow.add_node("analyze", analyze_jd_node)
    workflow.add_node("draft", generate_draft_node)
    
    workflow.set_entry_point("analyze")
    
    workflow.add_conditional_edges(
        "analyze",
        should_generate_draft,
        {
            "draft": "draft",
            "end": END,
        }
    )
    
    workflow.add_edge("draft", END)
    
    return workflow.compile()


# =============================================================================
# 以下保留原有代码，供后续扩展使用
# =============================================================================

from .state import JobHunterState


def search_jobs(state: JobHunterState) -> dict:
    """搜索职位节点 - TODO"""
    return {"current_step": "search_complete"}


def filter_jobs(state: JobHunterState) -> dict:
    """筛选职位节点 - TODO"""
    return {"current_step": "filter_complete"}


def analyze_match(state: JobHunterState) -> dict:
    """匹配分析节点 - TODO"""
    return {"current_step": "analyze_complete"}


def notify_user(state: JobHunterState) -> dict:
    """通知用户节点 - TODO"""
    return {"current_step": "notify_complete"}


def should_continue(state: JobHunterState) -> str:
    """路由决策函数"""
    if state.error_message:
        return END
    
    step_map = {
        "search_complete": "filter",
        "filter_complete": "analyze",
        "analyze_complete": "notify",
        "notify_complete": END,
    }
    
    return step_map.get(state.current_step, END)


def create_job_hunter_graph() -> StateGraph:
    """
    创建 Job Hunter Agent Graph (完整版 - TODO)
    
    流程:
    1. search_jobs: 搜索职位
    2. filter_jobs: 根据条件筛选
    3. analyze_match: 分析匹配度
    4. notify_user: 通知用户
    
    Returns:
        StateGraph: 编译后的图
    """
    # 创建图
    workflow = StateGraph(JobHunterState)
    
    # 添加节点
    workflow.add_node("search", search_jobs)
    workflow.add_node("filter", filter_jobs)
    workflow.add_node("analyze", analyze_match)
    workflow.add_node("notify", notify_user)
    
    # 设置入口
    workflow.set_entry_point("search")
    
    # 添加条件边
    workflow.add_conditional_edges(
        "search",
        should_continue,
        {"filter": "filter", END: END}
    )
    workflow.add_conditional_edges(
        "filter",
        should_continue,
        {"analyze": "analyze", END: END}
    )
    workflow.add_conditional_edges(
        "analyze",
        should_continue,
        {"notify": "notify", END: END}
    )
    workflow.add_edge("notify", END)
    
    return workflow.compile()
