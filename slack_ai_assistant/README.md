# Slack AI 助理集成

这是一个完整的Slack AI助理集成项目，支持将OpenAI GPT或Anthropic Claude等AI模型集成到Slack工作区中。

## 功能特性

✅ **核心功能**
- 自动响应Slack私信和提及消息
- 支持多种AI模型（OpenAI GPT-4、Claude等）
- 保持对话上下文（最近20-30条消息）
- 支持斜杠命令（/clear、/status）
- 对话历史管理

✅ **技术特性**
- Flask Web服务器
- Docker容器化部署
- 健康检查端点
- 完整的错误处理和日志记录
- 环境变量配置

## 快速开始

### 1. 配置Slack应用

访问 https://api.slack.com/apps 并配置您的Slack应用：

#### 必需权限（Bot Token Scopes）
- `chat:write` - 发送消息
- `im:write` - 发送私信
- `im:read` - 读取私信
- `im:history` - 查看私信历史
- `channels:read` - 访问频道信息
- `users:read` - 读取用户信息

#### 事件订阅
1. 进入 "Event Subscriptions"
2. 启用事件订阅
3. 设置请求URL: `https://your-domain.com/slack/events`
4. 订阅以下Bot事件：
   - `message.im` - 接收私信
   - `app_mention` - 被提及时触发

#### 斜杠命令（可选）
创建以下斜杠命令：
- `/clear` - 清空对话历史
- `/status` - 查看助理状态

### 2. 部署应用

#### 方案A：使用Railway（推荐，最简单）

1. 访问 [Railway.app](https://railway.app)
2. 点击 "New Project" → "Deploy from GitHub repo"
3. 选择本仓库
4. 添加环境变量：
   - `SLACK_BOT_TOKEN`
   - `SLACK_SIGNING_SECRET`
   - `OPENAI_API_KEY` 或 `ANTHROPIC_API_KEY`
5. Railway会自动部署并提供公网URL
6. 将URL配置到Slack应用的事件订阅中

#### 方案B：使用Docker

```bash
# 1. 复制环境变量模板
cp .env.example .env

# 2. 编辑.env文件，填入您的密钥
nano .env

# 3. 构建并启动服务
docker-compose up -d

# 4. 查看日志
docker-compose logs -f

# 5. 使用ngrok暴露本地端口（开发测试用）
ngrok http 3000
```

#### 方案C：直接运行Python

```bash
# 1. 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 设置环境变量
export SLACK_BOT_TOKEN=xoxb-your-token
export OPENAI_API_KEY=sk-your-key

# 4. 运行应用
python app.py
```

### 3. 配置Slack事件URL

1. 获取您的公网URL（Railway自动提供，或使用ngrok）
2. 在Slack应用设置中，将 `https://your-url/slack/events` 设置为事件订阅URL
3. Slack会发送验证请求，应用会自动响应

### 4. 测试

1. 在Slack中给您的机器人发送私信
2. 机器人应该会使用AI模型响应
3. 尝试命令：发送 `/clear` 清空历史

## 环境变量配置

| 变量名 | 必需 | 说明 | 默认值 |
|--------|------|------|--------|
| `SLACK_BOT_TOKEN` | ✅ | Slack Bot Token (xoxb-...) | - |
| `SLACK_SIGNING_SECRET` | ✅ | Slack签名密钥 | - |
| `OPENAI_API_KEY` | 二选一 | OpenAI API密钥 | - |
| `ANTHROPIC_API_KEY` | 二选一 | Anthropic API密钥 | - |
| `AI_MODEL` | ❌ | 使用的模型名称 | gpt-4 |
| `MAX_HISTORY` | ❌ | 保留的历史消息数 | 20 |
| `PORT` | ❌ | 服务端口 | 3000 |

## 支持的AI模型

### OpenAI
- `gpt-4`
- `gpt-4-turbo`
- `gpt-3.5-turbo`

### Anthropic
- `claude-3-opus-20240229`
- `claude-3-sonnet-20240229`
- `claude-3-haiku-20240307`

## API端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 根路径，返回服务信息 |
| `/health` | GET | 健康检查 |
| `/slack/events` | POST | Slack事件接收 |
| `/slack/commands` | POST | Slack斜杠命令 |

## 故障排查

### 问题1：Slack事件URL验证失败
- 确保应用正在运行且可通过公网访问
- 检查防火墙设置
- 查看应用日志

### 问题2：机器人不响应消息
- 确认已订阅正确的Bot事件
- 检查Bot Token权限
- 确认Bot已添加到工作区

### 问题3：AI响应失败
- 验证API密钥是否正确
- 检查API配额和余额
- 查看错误日志

## 开发和调试

```bash
# 启用调试模式
export FLASK_DEBUG=1

# 查看详细日志
python app.py

# 使用curl测试健康检查
curl http://localhost:3000/health
```

## 安全建议

1. 不要将 `.env` 文件提交到Git
2. 定期轮换API密钥
3. 使用HTTPS URL
4. 在生产环境中设置 `FLASK_DEBUG=0`
5. 考虑添加速率限制

## 许可证

MIT License

## 支持

如有问题，请创建Issue或联系维护者。
