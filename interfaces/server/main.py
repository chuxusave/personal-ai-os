"""
FastAPI HTTP 服务器

Step 4: 实现 Job Hunter Agent API
"""
import uuid
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from domain.user_context import load_profile, UserProfile
from domain.services.dingtalk import DingTalkClient
from config.settings import settings

# Job Hunter Agent 相关导入
from agents.job_hunter import graph, memory
from agents.job_hunter.state import AgentState, JobAnalysisResult

from .schemas import (
    JobAnalysisRequest,
    JobAnalysisResultDTO,
    AgentStatusResponse,
    UserActionRequest,
    UserActionResponse,
)


app = FastAPI(
    title="Personal AI OS",
    description="个人 AI 操作系统 API",
    version="0.1.0"
)


# =============================================================================
# 原有接口
# =============================================================================

class MessageRequest(BaseModel):
    """消息请求体"""
    content: str
    at_all: bool = False


class MessageResponse(BaseModel):
    """消息响应体"""
    success: bool
    message: str
    dry_run: bool = False


@app.get("/")
async def root():
    """API 根路径"""
    return {
        "name": "Personal AI OS",
        "version": "0.1.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


@app.get("/profile", response_model=UserProfile)
async def get_profile():
    """获取用户简历"""
    try:
        profile = load_profile()
        return profile
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/profile/summary")
async def get_profile_summary():
    """获取用户简历摘要"""
    try:
        profile = load_profile()
        return {"summary": profile.get_summary()}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/notify", response_model=MessageResponse)
async def send_notification(request: MessageRequest):
    """发送钉钉通知"""
    client = DingTalkClient()
    
    result = await client.send_message_async(
        content=request.content,
        at_all=request.at_all
    )
    
    return MessageResponse(
        success=result,
        message="消息发送成功" if result else "消息发送失败",
        dry_run=client.dry_run
    )


@app.get("/config/status")
async def get_config_status():
    """获取配置状态"""
    return {
        "environment": settings.env,
        "debug": settings.debug,
        "openai_configured": bool(settings.openai_api_key),
        "dingtalk_configured": bool(settings.dingtalk_webhook_token)
    }


# =============================================================================
# Job Hunter Agent API
# =============================================================================

def _convert_analysis_to_dto(analysis: Optional[JobAnalysisResult]) -> Optional[JobAnalysisResultDTO]:
    """将 JobAnalysisResult 转换为 DTO"""
    if analysis is None:
        return None
    return JobAnalysisResultDTO(
        score=analysis.score,
        match_level=analysis.match_level,
        match_reason=analysis.match_reason,
        missing_skills=analysis.missing_skills,
        highlight_skills=analysis.highlight_skills,
    )


@app.post("/api/v1/agent/job-hunt/analyze", response_model=AgentStatusResponse)
async def analyze_jd(request: JobAnalysisRequest):
    """
    分析 JD 匹配度
    
    启动 Job Hunter Agent，分析 JD 与用户简历的匹配度。
    如果匹配度为 High/Medium，流程会在 human_review 后暂停，等待用户确认。
    """
    # 生成或使用传入的 thread_id
    thread_id = request.thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    # 初始状态
    initial_state: AgentState = {
        "jd_text": request.jd_text,
    }
    
    try:
        # 运行 Agent（会在 interrupt_before 设置的节点前暂停）
        for _ in graph.stream(initial_state, config, stream_mode="values"):
            pass
        
        # 获取当前状态
        state = graph.get_state(config)
        current_values = state.values
        
        # 获取分析结果
        analysis = current_values.get("analysis")
        draft_message = current_values.get("draft_message", "")
        
        # 判断状态
        if not state.next:
            # 流程已结束（Low match 或执行完成）
            if analysis and analysis.match_level == "Low":
                status = "completed"
            else:
                status = "completed"
        else:
            # 流程在中断点暂停，等待用户确认
            status = "waiting_for_user"
        
        return AgentStatusResponse(
            thread_id=thread_id,
            status=status,
            analysis=_convert_analysis_to_dto(analysis),
            draft_message=draft_message if draft_message else None,
        )
        
    except Exception as e:
        return AgentStatusResponse(
            thread_id=thread_id,
            status="error",
            error_message=str(e),
        )


@app.post("/api/v1/agent/job-hunt/action", response_model=UserActionResponse)
async def handle_user_action(request: UserActionRequest):
    """
    处理用户操作
    
    接收用户对生成话术的决策：
    - approve: 批准发送
    - reject: 拒绝发送
    - edit: 修改话术后发送
    """
    config = {"configurable": {"thread_id": request.thread_id}}
    
    # 处理 reject - 不需要检查会话存在
    if request.action == "reject":
        return UserActionResponse(
            thread_id=request.thread_id,
            status="rejected",
        )
    
    # 检查会话是否存在（仅 approve/edit 需要）
    try:
        state = graph.get_state(config)
        if not state.values:
            raise HTTPException(
                status_code=404,
                detail=f"会话不存在: {request.thread_id}"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=404,
            detail=f"会话不存在或已过期: {request.thread_id}"
        )
    
    # 处理 edit - 更新话术
    if request.action == "edit":
        if not request.feedback:
            raise HTTPException(
                status_code=400,
                detail="action=edit 时必须提供 feedback 字段"
            )
        # 更新 State
        graph.update_state(config, {"draft_message": request.feedback})
    
    # 恢复执行（approve 或 edit 后）
    try:
        for _ in graph.stream(None, config, stream_mode="values"):
            pass
        
        # 获取最终状态
        final_state = graph.get_state(config)
        send_result = final_state.values.get("send_result", "")
        
        return UserActionResponse(
            thread_id=request.thread_id,
            status="completed",
            send_result=send_result,
        )
        
    except Exception as e:
        return UserActionResponse(
            thread_id=request.thread_id,
            status="error",
            error_message=str(e),
        )


@app.get("/api/v1/agent/job-hunt/status/{thread_id}", response_model=AgentStatusResponse)
async def get_agent_status(thread_id: str):
    """
    获取 Agent 会话状态
    
    查询指定 thread_id 的当前状态。
    """
    config = {"configurable": {"thread_id": thread_id}}
    
    try:
        state = graph.get_state(config)
        
        if not state.values:
            raise HTTPException(
                status_code=404,
                detail=f"会话不存在: {thread_id}"
            )
        
        current_values = state.values
        analysis = current_values.get("analysis")
        draft_message = current_values.get("draft_message", "")
        
        # 判断状态
        if not state.next:
            status = "completed"
        else:
            status = "waiting_for_user"
        
        return AgentStatusResponse(
            thread_id=thread_id,
            status=status,
            analysis=_convert_analysis_to_dto(analysis),
            draft_message=draft_message if draft_message else None,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        return AgentStatusResponse(
            thread_id=thread_id,
            status="error",
            error_message=str(e),
        )


# =============================================================================
# App Factory
# =============================================================================

def create_app() -> FastAPI:
    """创建 FastAPI 应用实例"""
    return app


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
