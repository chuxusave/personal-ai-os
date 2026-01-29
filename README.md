# Personal AI OS

基于 LangGraph 构建的个人 AI 助手系统，专注于求职场景的智能化工作流。

## 功能特性

### Job Hunter Agent
- **JD 分析**: 智能分析职位描述与用户简历的匹配度
- **话术生成**: 根据匹配结果自动生成个性化打招呼话术
- **Human-in-the-loop**: 支持人机协作，用户可审核、编辑后再发送
- **钉钉通知**: 集成钉钉 Webhook，支持消息推送

## 技术栈

- **Agent 框架**: LangGraph + LangChain
- **LLM**: DeepSeek (兼容 OpenAI API)
- **Web 服务**: FastAPI + Uvicorn
- **CLI**: Typer
- **配置管理**: Pydantic Settings
- **测试**: pytest

## 快速开始

### 环境安装

```bash
# 使用 conda 创建环境
conda env create -f environment.yml
conda activate personal-ai-os
```

### 配置

1. 复制环境变量配置文件：
```bash
cp config/.env.example config/.env
```

2. 编辑 `config/.env`，填入必要的配置：
```
OPENAI_API_KEY=your_deepseek_api_key
DINGTALK_WEBHOOK_TOKEN=your_dingtalk_token
```

3. 配置个人简历信息：编辑 `config/profile.yaml`

### 使用方式

```bash
# 查看环境配置
python manage.py check-env

# 查看个人简历
python manage.py profile

# 测试 LLM 连接
python manage.py test-llm

# 运行 Job Hunter 分析 JD
python manage.py job-hunt "职位描述文本..."

# 启动 HTTP 服务器
python manage.py server

# 启动 MCP Server (用于 Cursor/Claude Desktop 集成)
python manage.py mcp

# 运行测试
python manage.py test
python manage.py test -v  # 详细输出
python manage.py test --cov  # 覆盖率报告
```

## 项目结构

```
.
├── agents/             # Agent 实现
│   └── job_hunter/     # 求职助手 Agent
├── config/             # 配置文件
├── core/               # 核心模块 (LLM, 工具函数)
├── domain/             # 领域服务
├── interfaces/         # 接口层
│   ├── cli/            # 命令行接口
│   └── server/         # HTTP/MCP 服务
├── tests/              # 测试用例
├── manage.py           # 项目统一入口
└── environment.yml     # Conda 环境配置
```

## License

MIT
