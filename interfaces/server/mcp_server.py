"""
MCP Server - 将 Job Hunter Agent 暴露为 MCP 协议服务

支持在 Cursor / Claude Desktop 中直接调用 Agent 能力。

Tools:
- analyze_position: 分析 JD，返回匹配度评估和打招呼草稿
- confirm_send: 确认发送消息到钉钉
"""
import uuid
from typing import Optional

from mcp.server.fastmcp import FastMCP

from agents.job_hunter.graph import create_jd_analysis_graph_with_hitl
from agents.job_hunter.state import AgentState, JobAnalysisResult
from domain.services.dingtalk import get_dingtalk_client
from langgraph.checkpoint.memory import MemorySaver


# =============================================================================
# MCP Server 初始化
# =============================================================================

mcp = FastMCP(
    name="job-hunter",
    instructions="""
    Job Hunter Agent - 智能求职助手
    
    帮助分析职位描述(JD)与个人简历的匹配度，并生成打招呼话术。
    
    使用流程：
    1. 调用 analyze_position 分析 JD
    2. 根据返回的草稿，决定是否调用 confirm_send 发送
    """
)

# 为 MCP 会话创建独立的 checkpointer
_mcp_memory = MemorySaver()


# =============================================================================
# Tool 1: analyze_position
# =============================================================================

@mcp.tool()
def analyze_position(jd_text: str) -> str:
    """
    分析职位描述(JD)，评估匹配度并生成打招呼话术草稿。
    
    Args:
        jd_text: 职位描述文本
        
    Returns:
        包含匹配度评估和打招呼草稿的格式化结果
    """
    try:
        # 为每次分析创建唯一的 thread_id (MCP 无状态)
        thread_id = f"mcp-{uuid.uuid4().hex[:8]}"
        config = {"configurable": {"thread_id": thread_id}}
        
        # 创建新的 graph 实例
        graph = create_jd_analysis_graph_with_hitl(checkpointer=_mcp_memory)
        
        # 初始状态
        initial_state: AgentState = {
            "jd_text": jd_text,
        }
        
        # 运行到中断点 (send_message 之前)
        for _ in graph.stream(initial_state, config, stream_mode="values"):
            pass
        
        # 获取当前状态
        state = graph.get_state(config)
        current_values = state.values
        
        # 提取分析结果
        analysis: Optional[JobAnalysisResult] = current_values.get("analysis")
        draft_message: str = current_values.get("draft_message", "")
        
        # 检查流程是否提前结束（Low match）
        if not state.next:
            # Low match，流程已结束
            if analysis:
                return _format_low_match_result(analysis)
            else:
                return "❌ 分析失败：未能获取分析结果"
        
        # High/Medium match，有草稿
        return _format_analysis_result(analysis, draft_message)
        
    except Exception as e:
        return f"❌ 分析过程出错：{str(e)}"


def _format_analysis_result(
    analysis: Optional[JobAnalysisResult], 
    draft_message: str
) -> str:
    """格式化分析结果（High/Medium match）"""
    if not analysis:
        return "❌ 分析失败：未能获取分析结果"
    
    lines = [
        "## 📊 JD 匹配度分析结果",
        "",
        f"**匹配等级**: {analysis.match_level}",
        f"**匹配评分**: {analysis.score}/100",
        "",
        "### 📝 分析详情",
        f"**匹配原因**: {analysis.match_reason}",
        "",
    ]
    
    if analysis.highlight_skills:
        lines.append(f"**✅ 亮点技能**: {', '.join(analysis.highlight_skills)}")
    
    if analysis.missing_skills:
        lines.append(f"**⚠️ 缺少技能**: {', '.join(analysis.missing_skills)}")
    
    lines.extend([
        "",
        "---",
        "",
        "### 💬 打招呼话术草稿",
        "",
        draft_message,
        "",
        "---",
        "",
        "📌 **下一步**: ",
        "- 如果对上述草稿**满意**，请调用 `confirm_send` 工具发送",
        "- 如果**不满意**，请告诉我您的修改意见，我会重新生成",
    ])
    
    return "\n".join(lines)


def _format_low_match_result(analysis: JobAnalysisResult) -> str:
    """格式化 Low match 结果"""
    lines = [
        "## 📊 JD 匹配度分析结果",
        "",
        f"**匹配等级**: {analysis.match_level} ⚠️",
        f"**匹配评分**: {analysis.score}/100",
        "",
        "### 📝 分析详情",
        f"**不匹配原因**: {analysis.match_reason}",
        "",
    ]
    
    if analysis.highlight_skills:
        lines.append(f"**✅ 具备技能**: {', '.join(analysis.highlight_skills)}")
    
    if analysis.missing_skills:
        lines.append(f"**❌ 缺少技能**: {', '.join(analysis.missing_skills)}")
    
    lines.extend([
        "",
        "---",
        "",
        "🚫 **建议**: 该职位匹配度较低，暂不建议投递。",
    ])
    
    return "\n".join(lines)


# =============================================================================
# Tool 2: confirm_send
# =============================================================================

@mcp.tool()
def confirm_send(final_message: str) -> str:
    """
    确认发送打招呼消息到钉钉。
    
    在 MCP 模式下，直接调用钉钉服务发送消息，跳过 Graph 的 Resume 步骤。
    
    Args:
        final_message: 最终要发送的消息内容
        
    Returns:
        发送结果状态消息
    """
    try:
        # 获取钉钉客户端
        client = get_dingtalk_client()
        
        # 发送消息
        success = client.send_message(final_message)
        
        if success:
            if client.dry_run:
                return "✅ 发送成功 (Dry-Run 模式：消息已模拟发送，实际未发出)"
            else:
                return "✅ 发送成功！消息已发送到钉钉。"
        else:
            return "❌ 发送失败：钉钉接口返回错误，请检查 Token 配置。"
            
    except Exception as e:
        return f"❌ 发送失败：{str(e)}"


# =============================================================================
# 入口函数
# =============================================================================

def run_mcp_server():
    """
    启动 MCP Server (Stdio 模式)
    
    用于 Cursor / Claude Desktop 集成
    """
    mcp.run()


if __name__ == "__main__":
    run_mcp_server()
