"""
FastAPI 数据模型定义

Job Hunter Agent API 的请求/响应模型
"""
from typing import Optional, List, Literal
from pydantic import BaseModel, Field


# =============================================================================
# Job Hunter API 数据模型
# =============================================================================

class JobAnalysisRequest(BaseModel):
    """JD 分析请求"""
    jd_text: str = Field(..., description="职位描述文本")
    thread_id: Optional[str] = Field(
        default=None,
        description="会话 ID，不传则服务端自动生成"
    )


class JobAnalysisResultDTO(BaseModel):
    """JD 分析结果 DTO"""
    score: int = Field(description="匹配度评分 (0-100)")
    match_level: Literal["Low", "Medium", "High"] = Field(description="匹配等级")
    match_reason: str = Field(description="匹配原因")
    missing_skills: List[str] = Field(default_factory=list, description="缺少的技能")
    highlight_skills: List[str] = Field(default_factory=list, description="亮点技能")


class AgentStatusResponse(BaseModel):
    """Agent 状态响应"""
    thread_id: str = Field(description="会话 ID")
    status: Literal["processing", "waiting_for_user", "completed", "error"] = Field(
        description="当前状态"
    )
    analysis: Optional[JobAnalysisResultDTO] = Field(
        default=None,
        description="分析结果"
    )
    draft_message: Optional[str] = Field(
        default=None,
        description="等待确认的话术"
    )
    error_message: Optional[str] = Field(
        default=None,
        description="错误信息"
    )


class UserActionRequest(BaseModel):
    """用户操作请求"""
    thread_id: str = Field(..., description="会话 ID")
    action: Literal["approve", "reject", "edit"] = Field(
        description="用户操作：approve=批准发送, reject=拒绝, edit=编辑后发送"
    )
    feedback: Optional[str] = Field(
        default=None,
        description="当 action=edit 时必填，即修改后的话术"
    )


class UserActionResponse(BaseModel):
    """用户操作响应"""
    thread_id: str = Field(description="会话 ID")
    status: Literal["completed", "rejected", "error"] = Field(
        description="操作结果状态"
    )
    send_result: Optional[str] = Field(
        default=None,
        description="发送结果"
    )
    error_message: Optional[str] = Field(
        default=None,
        description="错误信息"
    )
