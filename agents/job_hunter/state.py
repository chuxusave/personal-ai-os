"""
Job Hunter Agent - 状态定义
"""
from typing import List, Optional, Annotated, Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph.message import add_messages


# =============================================================================
# Step 2: JD 分析工作流的数据结构
# =============================================================================

class JobAnalysisResult(BaseModel):
    """
    JD 分析结果 - 用于 LLM 的结构化输出 (Structured Output)
    """
    score: int = Field(
        description="匹配度评分 (0-100)",
        ge=0,
        le=100
    )
    match_level: Literal["Low", "Medium", "High"] = Field(
        description="匹配等级"
    )
    match_reason: str = Field(
        description="简述匹配/不匹配原因"
    )
    missing_skills: List[str] = Field(
        default_factory=list,
        description="缺少的关键技能"
    )
    highlight_skills: List[str] = Field(
        default_factory=list,
        description="我具备的亮点技能"
    )


class AgentState(TypedDict, total=False):
    """
    JD 分析工作流的状态 (TypedDict for LangGraph)
    
    Step 3: 添加 HITL 支持字段
    """
    jd_text: str  # 输入的 JD 文本
    user_profile: dict  # 注入的简历上下文
    analysis: Optional[JobAnalysisResult]  # 结构化分析结果
    draft_message: str  # 生成的打招呼话术
    # Step 3: HITL 字段
    human_approved: bool  # 用户是否已确认
    send_result: str  # 发送结果记录


# =============================================================================
# 原有数据结构（保留以便后续扩展）
# =============================================================================

class JobInfo(BaseModel):
    """职位信息"""
    title: str = Field(description="职位名称")
    company: str = Field(description="公司名称")
    salary_range: Optional[str] = Field(default=None, description="薪资范围")
    location: str = Field(description="工作地点")
    description: str = Field(default="", description="职位描述")
    url: Optional[str] = Field(default=None, description="职位链接")
    match_score: float = Field(default=0.0, description="匹配度评分")


class JobHunterState(BaseModel):
    """
    Job Hunter Agent 状态
    
    用于追踪求职流程中的各种状态信息
    """
    # 消息历史
    messages: Annotated[list, add_messages] = Field(default_factory=list)
    
    # 搜索条件
    search_keywords: List[str] = Field(default_factory=list, description="搜索关键词")
    target_companies: List[str] = Field(default_factory=list, description="目标公司")
    
    # 职位结果
    found_jobs: List[JobInfo] = Field(default_factory=list, description="发现的职位")
    matched_jobs: List[JobInfo] = Field(default_factory=list, description="匹配的职位")
    
    # 流程状态
    current_step: str = Field(default="init", description="当前步骤")
    error_message: Optional[str] = Field(default=None, description="错误信息")
    
    class Config:
        arbitrary_types_allowed = True
