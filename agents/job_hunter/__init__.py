"""Job Hunter Agent 模块"""

# Step 2: JD 分析工作流
from .state import AgentState, JobAnalysisResult
from .graph import graph, create_jd_analysis_graph
from .nodes import analyze_jd_node, generate_draft_node, should_generate_draft

# Step 3: HITL 支持
from .graph import memory, create_jd_analysis_graph_with_hitl
from .nodes import human_review_node, send_message_node

# 原有模块（保留）
from .state import JobHunterState
from .graph import create_job_hunter_graph

__all__ = [
    # Step 2 exports
    "AgentState",
    "JobAnalysisResult",
    "graph",
    "create_jd_analysis_graph",
    "analyze_jd_node",
    "generate_draft_node",
    "should_generate_draft",
    # Step 3 exports
    "memory",
    "create_jd_analysis_graph_with_hitl",
    "human_review_node",
    "send_message_node",
    # Legacy exports
    "JobHunterState",
    "create_job_hunter_graph",
]
