"""
CLI 命令行接口
"""
import typer

from domain.user_context import load_profile
from domain.services.dingtalk import DingTalkClient
from config.settings import settings

app = typer.Typer(
    name="personal-ai-os",
    help="Personal AI OS - 个人 AI 操作系统",
    add_completion=False
)


@app.command()
def check_env():
    """检查环境配置，打印 Profile 摘要"""
    typer.echo("=" * 50)
    typer.echo("🔍 Personal AI OS - 环境检查")
    typer.echo("=" * 50)
    
    # 加载并显示 Profile
    try:
        profile = load_profile()
        typer.echo("\n📋 Profile 加载成功:")
        typer.echo(profile.get_summary())
    except FileNotFoundError as e:
        typer.echo(f"\n❌ Profile 加载失败: {e}", err=True)
        raise typer.Exit(1)
    
    # 检查环境变量
    typer.echo("\n🔧 环境配置:")
    typer.echo(f"  - 环境: {settings.env}")
    typer.echo(f"  - Debug: {settings.debug}")
    typer.echo(f"  - OpenAI API Key: {'✅ 已配置' if settings.openai_api_key else '❌ 未配置'}")
    typer.echo(f"  - DingTalk Token: {'✅ 已配置' if settings.dingtalk_webhook_token else '⚠️ 未配置 (Dry-Run)'}")
    
    typer.echo("\n✅ 环境检查完成!")


@app.command()
def notify(message: str = typer.Argument(..., help="要发送的消息内容")):
    """发送钉钉通知消息"""
    client = DingTalkClient()
    
    if client.dry_run:
        typer.echo("⚠️ 当前为 Dry-Run 模式，消息不会真正发送")
    
    result = client.send_message(message)
    
    if result:
        typer.echo("✅ 消息发送成功!")
    else:
        typer.echo("❌ 消息发送失败!", err=True)
        raise typer.Exit(1)


@app.command()
def profile():
    """显示完整的用户简历信息"""
    try:
        user_profile = load_profile()
        
        typer.echo("\n👤 用户简历")
        typer.echo("=" * 50)
        
        # 基本信息
        typer.echo("\n📌 基本信息:")
        typer.echo(f"  角色: {user_profile.basic_info.role}")
        typer.echo(f"  经验: {user_profile.basic_info.experience_years} 年")
        typer.echo(f"  城市: {user_profile.basic_info.location}")
        typer.echo(f"  简介: {user_profile.basic_info.summary}")
        
        # 技能
        typer.echo("\n💡 技能:")
        typer.echo(f"  前端: {', '.join(user_profile.skills.frontend)}")
        typer.echo(f"  AI: {', '.join(user_profile.skills.ai)}")
        typer.echo(f"  后端: {', '.join(user_profile.skills.backend)}")
        
        # 偏好
        typer.echo("\n🎯 求职偏好:")
        typer.echo(f"  最低薪资: {user_profile.preferences.min_salary}")
        typer.echo(f"  目标职位: {', '.join(user_profile.preferences.target_positions)}")
        typer.echo(f"  期望城市: {', '.join(user_profile.preferences.preferred_cities)}")
        
        # 亮点
        if user_profile.career_highlights:
            typer.echo("\n⭐ 职业亮点:")
            for highlight in user_profile.career_highlights:
                typer.echo(f"  • {highlight}")
                
    except FileNotFoundError as e:
        typer.echo(f"❌ 加载失败: {e}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
