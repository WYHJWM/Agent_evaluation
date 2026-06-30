# Slack AI助理集成

这是一个完整的Slack AI助理集成项目，可以让您在Slack中拥有一个智能AI助手，自动响应消息并提供帮助。

## 功能特性

- ✅ 自动响应Slack私信和频道消息
- ✅ 支持多种AI模型（OpenAI GPT-4、Claude）
- ✅ 保持对话上下文（最近20条消息）
- ✅ 支持Slash命令（如 `/clear` 清空对话历史）
- ✅ 完整的错误处理和日志记录
- ✅ 易于部署和配置

## 快速开始

### 1. 前置要求

- Python 3.8+
- Slack工作区管理员权限
- AI API密钥（OpenAI或Anthropic任选其一）

### 2. 配置Slack应用

#### 2.1 创建Slack应用

1. 访问 https://api.slack.com/apps
2. 点击 "Create New App" → "From scratch"
3. 输入应用名称（如 "Small-Weibo"）
4. 选择您的工作区

#### 2.2 配置权限（OAuth & Permissions）

在左侧菜单找到 "OAuth & Permissions"，添加以下Bot Token Scopes：

**必需权限：**
- `app_mentions:read` - 读取@提及
- `channels:history` - 读取公开频道消息历史
- `channels:read` - 查看公开频道信息
- `chat:write` - 发送消息
- `im:history` - 读取私信历史
- `im:read` - 查看私信信息
- `im:write` - 发送私信
- `users:read` - 查看用户信息

#### 2.3 启用事件订阅（Event Subscriptions）

1. 在左侧菜单找到 "Event Subscriptions"
2. 打开 "Enable Events" 开关
3. 在 "Request URL" 中填入：`https://your-server-domain.com/slack/events`
   - 注意：需要先部署服务器后才能验证此URL
4. 在 "Subscribe to bot events" 中添加以下事件：
   - `message.im` - 私信消息
   - `message.channels` - 频道消息（如果需要在频道中响应）
   - `app_mention` - @提及

#### 2.4 安装应用

1. 在 "OAuth & Permissions" 页面
2. 点击 "Install to Workspace"
3. 授权应用
4. 复制 "Bot User OAuth Token"（以 `xoxb-` 开头）

### 3. 本地开发设置

#### 3.1 安装依赖

```bash
cd slack_integration
pip install -r requirements.txt
```

#### 3.2 配置环境变量

复制 `.env.example` 为 `.env`：

```bash
cp .env.example .env
```

编辑 `.env` 文件，填入以下信息：

```env
# Slack Bot Token (从 OAuth & Permissions 获取)
SLACK_BOT_TOKEN=xoxb-your-token-here

# Slack Signing Secret (从 Basic Information 获取)
SLACK_SIGNING_SECRET=your-signing-secret

# AI模型提供商 (openai 或 anthropic)
AI_MODEL_PROVIDER=openai

# OpenAI API密钥
OPENAI_API_KEY=sk-your-key

# 或者使用Anthropic
# AI_MODEL_PROVIDER=anthropic
# ANTHROPIC_API_KEY=sk-ant-your-key
```

#### 3.3 使用ngrok进行本地测试

由于Slack需要一个公开的HTTPS URL，您需要使用ngrok将本地服务器暴露到公网：

```bash
# 安装ngrok (如果还没安装)
# macOS: brew install ngrok
# Linux: sudo snap install ngrok
# Windows: 从 https://ngrok.com/download 下载

# 启动ngrok
ngrok http 3000
```

ngrok会给您一个公开URL，如：`https://abc123.ngrok.io`

然后：
1. 将这个URL配置到Slack的 "Event Subscriptions" → "Request URL"：
   `https://abc123.ngrok.io/slack/events`
2. 等待Slack验证URL（显示绿色勾号）

#### 3.4 启动服务器

```bash
python app.py
```

您应该看到：

```
INFO:__main__:启动Slack AI助理服务器，使用 openai 作为AI提供商
INFO:werkzeug: * Running on http://0.0.0.0:3000
```

### 4. 测试

1. 在Slack中，找到您的应用（如 "Small-Weibo"）
2. 点击应用，打开与它的私信对话
3. 发送消息："你好！"
4. 应用应该会自动回复

## 生产环境部署

### 方案1：使用云服务器（推荐）

#### 在Ubuntu/Debian服务器上部署

```bash
# 1. 安装Python和必要工具
sudo apt update
sudo apt install python3 python3-pip nginx -y

# 2. 克隆代码
cd /opt
git clone <your-repo-url>
cd <repo>/slack_integration

# 3. 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 4. 安装依赖
pip install -r requirements.txt

# 5. 配置环境变量
nano .env  # 填入您的配置

# 6. 使用Gunicorn运行
gunicorn -w 4 -b 0.0.0.0:3000 app:app
```

#### 使用systemd设置自动启动

创建服务文件 `/etc/systemd/system/slack-ai-assistant.service`：

```ini
[Unit]
Description=Slack AI Assistant
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/opt/<repo>/slack_integration
Environment="PATH=/opt/<repo>/slack_integration/venv/bin"
ExecStart=/opt/<repo>/slack_integration/venv/bin/gunicorn -w 4 -b 0.0.0.0:3000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```

启动服务：

```bash
sudo systemctl daemon-reload
sudo systemctl start slack-ai-assistant
sudo systemctl enable slack-ai-assistant
```

#### 配置Nginx反向代理

创建Nginx配置 `/etc/nginx/sites-available/slack-ai-assistant`：

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

启用配置：

```bash
sudo ln -s /etc/nginx/sites-available/slack-ai-assistant /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

安装SSL证书（使用Let's Encrypt）：

```bash
sudo apt install certbot python3-certbot-nginx -y
sudo certbot --nginx -d your-domain.com
```

### 方案2：使用Docker部署

创建 `Dockerfile`：

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 3000

CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:3000", "app:app"]
```

创建 `docker-compose.yml`：

```yaml
version: '3.8'

services:
  slack-ai-assistant:
    build: .
    ports:
      - "3000:3000"
    env_file:
      - .env
    restart: always
```

运行：

```bash
docker-compose up -d
```

### 方案3：使用云平台（Heroku/Railway/Render）

#### Railway.app部署（最简单）

1. 访问 https://railway.app
2. 点击 "New Project" → "Deploy from GitHub repo"
3. 选择您的仓库
4. 在 "Variables" 中添加环境变量：
   - `SLACK_BOT_TOKEN`
   - `SLACK_SIGNING_SECRET`
   - `AI_MODEL_PROVIDER`
   - `OPENAI_API_KEY` 或 `ANTHROPIC_API_KEY`
5. Railway会自动检测Python应用并部署
6. 获取生成的URL（如 `https://your-app.railway.app`）
7. 将此URL配置到Slack的事件订阅中

## 高级配置

### 自定义AI行为

编辑 `app.py` 中的系统提示词：

```python
system="你是一个友好、专业的AI助手，名字叫Small-Weibo。你在Slack中帮助用户解答问题。回答要简洁明了，富有帮助性。"
```

### 添加Slash命令

1. 在Slack App配置中，进入 "Slash Commands"
2. 点击 "Create New Command"
3. 配置命令：
   - Command: `/clear`
   - Request URL: `https://your-domain.com/slack/commands/clear`
   - Short Description: "清除对话历史"
4. 保存并重新安装应用

### 添加更多功能

您可以在 `app.py` 中添加更多端点和功能，例如：

- 文件处理
- 图片生成
- 数据库存储对话历史
- 与其他API集成

## 故障排查

### 问题1：Slack事件URL验证失败

**解决方案：**
- 确保服务器正在运行
- 检查URL是否正确（必须是HTTPS）
- 查看服务器日志确认收到了challenge请求

### 问题2：机器人不响应消息

**检查清单：**
1. 确认已订阅正确的事件（`message.im`, `app_mention`）
2. 确认Bot Token权限正确
3. 检查服务器日志是否有错误
4. 确认AI API密钥有效

### 问题3：AI回复错误

**解决方案：**
- 检查AI_MODEL_PROVIDER设置是否正确
- 验证API密钥是否有效
- 查看详细错误日志

## 安全最佳实践

1. **永远不要将 `.env` 文件提交到Git**
   - 已添加到 `.gitignore`

2. **使用环境变量存储敏感信息**
   - 在生产环境中使用云平台的密钥管理服务

3. **验证Slack请求签名**
   - 可以添加签名验证中间件（参考Slack SDK文档）

4. **限制API调用频率**
   - 可以添加速率限制防止滥用

## 成本预估

### OpenAI GPT-4
- 每1000条消息约 $0.50-2.00（取决于消息长度）

### Anthropic Claude
- 每1000条消息约 $0.40-1.60

### 服务器
- 小型VPS：$5-10/月
- Railway/Render：免费套餐或$5/月起

## 许可证

MIT License

## 支持

如有问题，请：
1. 查看服务器日志
2. 检查Slack应用配置
3. 参考Slack API文档：https://api.slack.com/
4. 参考AI API文档：
   - OpenAI: https://platform.openai.com/docs
   - Anthropic: https://docs.anthropic.com/

## 下一步

1. ✅ 基础功能已实现
2. 可选增强：
   - [ ] 添加数据库存储对话历史
   - [ ] 实现多用户并发处理
   - [ ] 添加富文本格式化（Slack Block Kit）
   - [ ] 集成更多AI功能（图片生成、语音转文本等）
   - [ ] 实现工作流自动化
