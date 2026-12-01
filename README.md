# DeerFlow Harness Agent

这是一个基于 `deerflow-harness` 的嵌入式智能体服务。它直接使用 DeerFlow 2 的
`DeerFlowClient`、LangGraph、middleware、本地 sandbox、技能、规划和子智能体能力，
并通过 FastAPI 提供同步对话、SSE 流式事件和线程历史接口。

## 能力

- DeerFlow 原生 middleware 链、工具调用循环和 LangGraph checkpoint
- 文件读取/写入、glob、grep 和 DuckDuckGo 搜索工具
- 可选的 todo 规划和子智能体任务分派
- SQLite 线程持久化，同一个 `thread_id` 可继续多轮对话
- `chat` JSON 接口和 `messages-tuple`/`values`/`end` SSE 事件
- 没有模型密钥时服务仍可启动，`/health` 返回 `degraded`，对话接口返回明确的 503

## 启动

项目使用 Python 3.12 或 3.13，`deerflow-harness` 锁定在官方仓库的固定提交。

```bash
cp .env.example .env
# 编辑 .env，填写 deepseek_api_key
uv sync --all-groups
uv run uvicorn main:app --reload
```

打开 <http://127.0.0.1:8000/docs> 查看 OpenAPI 文档。

健康检查：

```bash
curl http://127.0.0.1:8000/health
```

普通对话：

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"检查当前项目并总结技术栈","thread_id":"demo-1"}'
```

流式对话：

```bash
curl -N -X POST http://127.0.0.1:8000/api/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"message":"列出当前目录，然后解释代码结构","thread_id":"demo-1"}'
```

查看线程历史：

```bash
curl http://127.0.0.1:8000/api/threads/demo-1
```

## 配置

模型 profile 在 `config.yaml` 的 `models` 中定义，默认使用 DeepSeek Flash：

- Base URL：`https://api.deepseek.com`
- Model：`deepseek-flash`

| 环境变量 | 作用 |
| --- | --- |
| `deepseek_api_key` | DeepSeek API 密钥 |
| `HARNESS_MODEL_PROFILE` | 选择 `config.yaml` 中的模型 profile |
| `HARNESS_PLAN_MODE` | 是否启用 DeerFlow 的 todo 规划 middleware |
| `HARNESS_SUBAGENT_ENABLED` | 是否暴露原生 `task` 子智能体工具 |
| `HARNESS_THINKING_ENABLED` | 是否向 provider 请求 thinking 模式 |
| `DEER_FLOW_HOME` | checkpoint、sandbox 和运行数据目录 |

自定义 Agent 技能放在 `skills/public/<name>/SKILL.md`。当前
`harness-operator` 技能约定了检查、规划、执行和验证的工作流。

## 安全边界

默认使用 `LocalSandboxProvider`，它只暴露 DeerFlow 的工作区文件工具，不开放宿主机
`bash`。这种模式适合本地可信开发环境，也不应直接暴露到不可信网络。

如果任务需要命令执行，请在 `config.yaml` 中切换到
`deerflow.community.aio_sandbox:AioSandboxProvider` 等隔离 sandbox，并重新加入
`deerflow.sandbox.tools:bash_tool`。生产部署还应增加认证、请求限流和工具审批策略。
