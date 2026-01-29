#!/usr/bin/env python
"""
Personal AI OS - 项目统一入口脚本
"""
import subprocess
import sys
from pathlib import Path

import typer

# 确保项目根目录在 Python 路径中
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

app = typer.Typer(
    name="manage",
    help="Personal AI OS 管理脚本",
    add_completion=False
)


@app.command("check-env")
def check_env():
    """检查环境配置，打印 Profile 摘要"""
    from interfaces.cli.main import check_env as cli_check_env
    cli_check_env()


@app.command("test")
def run_tests(
    verbose: bool = typer.Option(False, "-v", "--verbose", help="详细输出"),
    coverage: bool = typer.Option(False, "--cov", help="生成覆盖率报告"),
    module: str = typer.Option(None, "-m", "--module", help="指定测试模块")
):
    """运行 pytest 测试套件"""
    typer.echo("🧪 运行测试套件...")
    typer.echo("=" * 50)
    
    cmd = ["pytest"]
    
    if verbose:
        cmd.append("-v")
    
    if coverage:
        cmd.extend(["--cov=.", "--cov-report=term-missing"])
    
    if module:
        cmd.append(f"tests/test_{module}.py")
    
    try:
        result = subprocess.run(cmd, cwd=PROJECT_ROOT)
        sys.exit(result.returncode)
    except FileNotFoundError:
        typer.echo("❌ pytest 未安装，请先运行: pip install pytest", err=True)
        sys.exit(1)


@app.command("profile")
def show_profile():
    """显示完整的用户简历信息"""
    from interfaces.cli.main import profile as cli_profile
    cli_profile()


@app.command("notify")
def send_notify(message: str = typer.Argument(..., help="要发送的消息")):
    """发送钉钉通知"""
    from interfaces.cli.main import notify as cli_notify
    cli_notify(message)


@app.command("server")
def run_server(
    host: str = typer.Option("0.0.0.0", help="绑定主机"),
    port: int = typer.Option(8000, help="端口号"),
    reload: bool = typer.Option(True, help="热重载")
):
    """启动 FastAPI HTTP 服务器"""
    typer.echo(f"🚀 启动服务器 http://{host}:{port}")
    
    try:
        import uvicorn
        uvicorn.run(
            "interfaces.server.main:app",
            host=host,
            port=port,
            reload=reload
        )
    except ImportError:
        typer.echo("❌ uvicorn 未安装，请先运行: pip install uvicorn", err=True)
        sys.exit(1)


@app.command("version")
def show_version():
    """显示版本信息"""
    typer.echo("Personal AI OS v0.1.0")
    typer.echo("Python " + sys.version)


@app.command("mcp")
def run_mcp():
    """
    启动 MCP Server (Stdio 模式)
    
    用于 Cursor / Claude Desktop 集成。
    """
    typer.echo("🚀 启动 MCP Server (Stdio 模式)...", err=True)
    
    try:
        from interfaces.server.mcp_server import run_mcp_server
        run_mcp_server()
    except ImportError as e:
        typer.echo(f"❌ 缺少依赖: {e}", err=True)
        typer.echo("请先安装: pip install mcp", err=True)
        sys.exit(1)
    except Exception as e:
        typer.echo(f"❌ MCP Server 启动失败: {e}", err=True)
        sys.exit(1)


@app.command("test-llm")
def test_llm():
    """测试 LLM API 连接"""
    from core.llm import get_llm_client
    from config.settings import settings
    
    typer.echo("🔍 测试 LLM API 连接...")
    typer.echo(f"   Base URL: {settings.openai_base_url}")
    typer.echo(f"   API Key: {settings.openai_api_key[:10]}..." if settings.openai_api_key else "   API Key: 未配置")
    
    try:
        llm = get_llm_client()
        typer.echo("\n⏳ 正在调用 API...")
        response = llm.chat.invoke("你好，请用一句话回复")
        typer.echo(f"\n✅ 连接成功! 响应: {response.content}")
    except Exception as e:
        typer.echo(f"\n❌ 连接失败: {e}", err=True)
        raise typer.Exit(1)


@app.command("job-hunt")
def job_hunt(
    jd_text: str = typer.Argument(..., help="JD 文本内容"),
    thread_id: str = typer.Option("cli-test", help="会话 Thread ID")
):
    """
    运行 Job Hunter Agent 分析 JD
    
    支持 Human-in-the-loop：分析完成后暂停，等待用户确认是否发送。
    """
    from agents.job_hunter import graph, memory
    from agents.job_hunter.state import AgentState
    from langgraph.checkpoint.memory import MemorySaver
    
    typer.echo("🔍 Job Hunter Agent 启动...")
    typer.echo("=" * 50)
    
    # 配置 thread_id
    config = {"configurable": {"thread_id": thread_id}}
    
    # 初始状态
    initial_state: AgentState = {
        "jd_text": jd_text,
    }
    
    # =================================================================
    # 阶段 1: 运行分析和生成话术
    # =================================================================
    typer.echo("\n🧠 正在分析 JD...")
    
    try:
        for event in graph.stream(initial_state, config, stream_mode="values"):
            # 打印中间状态
            if "analysis" in event and event["analysis"]:
                analysis = event["analysis"]
                typer.echo(f"\n📊 分析结果:")
                typer.echo(f"   匹配度: {analysis.match_level} ({analysis.score}分)")
                typer.echo(f"   原因: {analysis.match_reason}")
                if analysis.highlight_skills:
                    typer.echo(f"   亮点技能: {', '.join(analysis.highlight_skills)}")
                if analysis.missing_skills:
                    typer.echo(f"   缺少技能: {', '.join(analysis.missing_skills)}")
    except Exception as e:
        typer.echo(f"\n❌ 分析失败: {e}", err=True)
        raise typer.Exit(1)
    
    # =================================================================
    # 阶段 2: 检查是否在中断点暂停
    # =================================================================
    state = graph.get_state(config)
    
    # 如果流程已结束（Low match），直接退出
    if not state.next:
        typer.echo("\n🚫 匹配度过低，流程结束。")
        return
    
    # 获取生成的话术
    current_values = state.values
    draft_message = current_values.get("draft_message", "")
    
    typer.echo("\n" + "=" * 50)
    typer.echo("📝 生成的打招呼话术:")
    typer.echo("-" * 50)
    typer.echo(draft_message)
    typer.echo("-" * 50)
    
    # =================================================================
    # 阶段 3: 人机交互
    # =================================================================
    typer.echo("\n⏸️  流程已暂停，等待您的确认...")
    
    # 询问是否发送
    action = typer.prompt(
        "\n请选择操作 [y=发送, n=取消, e=编辑]",
        default="y"
    ).lower()
    
    if action == "n":
        typer.echo("\n❌ 已取消发送。")
        return
    
    if action == "e":
        # 编辑模式：允许用户修改话术
        typer.echo("\n✏️  请输入新的话术 (直接回车保留原文):")
        new_message = typer.prompt("新话术", default=draft_message)
        
        if new_message != draft_message:
            # 更新 State
            graph.update_state(
                config,
                {"draft_message": new_message}
            )
            typer.echo("✅ 话术已更新!")
    
    # =================================================================
    # 阶段 4: 恢复执行，发送消息
    # =================================================================
    typer.echo("\n🚀 正在发送...")
    
    try:
        # 传入 None 恢复执行
        for event in graph.stream(None, config, stream_mode="values"):
            pass
        
        # 获取最终状态
        final_state = graph.get_state(config)
        send_result = final_state.values.get("send_result", "")
        
        typer.echo("\n" + "=" * 50)
        typer.echo(f"✅ 完成! {send_result}")
        typer.echo("=" * 50)
        
    except Exception as e:
        typer.echo(f"\n❌ 发送失败: {e}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
