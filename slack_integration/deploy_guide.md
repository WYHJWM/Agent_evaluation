# Slack AI助理部署指南

本指南提供了详细的、针对中国用户的部署步骤。

## 目录

1. [前期准备](#1-前期准备)
2. [Slack应用配置](#2-slack应用配置)
3. [服务器部署](#3-服务器部署)
4. [测试和验证](#4-测试和验证)
5. [常见问题](#5-常见问题)

---

## 1. 前期准备

### 1.1 需要的账号和密钥

- [ ] Slack工作区（你已经有了：Calcvest）
- [ ] Slack应用（你已经创建了：Demo App / Small-Weibo）
- [ ] 云服务器或云平台账号（选择其一）：
  - 阿里云、腾讯云、华为云（国内）
  - AWS、DigitalOcean、Vultr（国外）
  - Railway.app、Render.com（最简单，推荐新手）
- [ ] AI API密钥（选择其一）：
  - OpenAI API Key（需要国外信用卡）
  - Anthropic Claude API Key（需要国外信用卡）
  - 或使用国内AI服务（需修改代码）

### 1.2 获取Slack配置信息

您需要从Slack App配置页面获取以下信息：

**Bot Token:**
1. 访问 https://api.slack.com/apps
2. 选择您的应用
3. 进入 "OAuth & Permissions"
4. 复制 "Bot User OAuth Token"（以 `xoxb-` 开头）

**Signing Secret:**

1. 访问 https://api.slack.com/apps
2. 选择 "Demo App"
3. 进入 "Basic Information"
4. 在 "App Credentials" 部分找到 "Signing Secret"
5. 点击 "Show" 并复制

---

## 2. Slack应用配置

### 2.1 确认权限配置

在 "OAuth & Permissions" 页面，确保有以下权限：

**已配置的权限（从截图看到）：**
- ✅ `channels:read`
- ✅ `chat:write`
- ✅ `im:write`
- ✅ `users:read`

**需要添加的权限：**
- `app_mentions:read` - 读取@提及
- `im:read` - 查看私信信息
- `im:history` - 读取私信历史（你已经添加过）

如果需要在频道中使用：
- `channels:history` - 读取频道历史

添加权限后，点击页面顶部的 "Reinstall to Workspace" 重新安装。

### 2.2 配置事件订阅

**重要：这一步需要在部署服务器后才能完成！**

先跳过这一步，部署服务器后再回来配置。

---

## 3. 服务器部署

### 方案A：使用Railway.app（最简单，推荐）

#### 步骤1：准备代码仓库

```bash
# 如果还没有Git仓库，初始化一个
cd /path/to/slack_integration
git init
git add .
git commit -m "Initial commit: Slack AI Assistant"

# 推送到GitHub（如果还没有）
# 1. 在GitHub创建新仓库
# 2. 推送代码
git remote add origin https://github.com/your-username/your-repo.git
git push -u origin main
```

#### 步骤2：在Railway部署

1. 访问 https://railway.app 并注册/登录
2. 点击 "New Project"
3. 选择 "Deploy from GitHub repo"
4. 授权Railway访问您的GitHub
5. 选择包含 `slack_integration` 的仓库
6. Railway会自动检测到Python应用

#### 步骤3：配置环境变量

在Railway项目中：

1. 点击项目
2. 进入 "Variables" 标签
3. 添加以下变量：

```
SLACK_BOT_TOKEN=xoxb-your-token-here
SLACK_SIGNING_SECRET=(从Slack Basic Information获取)
AI_MODEL_PROVIDER=openai
OPENAI_API_KEY=(您的OpenAI密钥)
```

或者使用Claude：

```
AI_MODEL_PROVIDER=anthropic
ANTHROPIC_API_KEY=(您的Anthropic密钥)
```

#### 步骤4：获取部署URL

1. 等待部署完成（通常2-3分钟）
2. 在 "Settings" → "Domains" 中找到自动生成的URL
3. 例如：`https://your-app-production.up.railway.app`
4. 测试健康检查：访问 `https://your-app-production.up.railway.app/health`

#### 步骤5：配置Slack事件订阅

1. 回到 https://api.slack.com/apps
2. 选择 "Demo App"
3. 进入 "Event Subscriptions"
4. 打开 "Enable Events" 开关
5. 在 "Request URL" 填入：`https://your-app-production.up.railway.app/slack/events`
6. 等待验证（应该显示绿色勾号✓）
7. 在 "Subscribe to bot events" 添加：
   - `message.im` - 私信消息
   - `app_mention` - @提及
8. 保存更改

**完成！** 现在可以测试了。

---

### 方案B：使用阿里云/腾讯云服务器

#### 步骤1：购买并连接服务器

1. 购买一台云服务器（最低配置即可：1核2G）
2. 操作系统选择 Ubuntu 22.04
3. 获取服务器IP地址和SSH密钥
4. 连接到服务器：

```bash
ssh root@your-server-ip
```

#### 步骤2：安装必要软件

```bash
# 更新系统
apt update && apt upgrade -y

# 安装Python、Nginx、Git
apt install python3 python3-pip python3-venv nginx git -y

# 安装certbot（用于SSL证书）
apt install certbot python3-certbot-nginx -y
```

#### 步骤3：部署应用

```bash
# 创建应用目录
mkdir -p /opt/apps
cd /opt/apps

# 克隆代码（或上传代码）
git clone https://github.com/your-username/your-repo.git
cd your-repo/slack_integration

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 创建.env文件
nano .env
```

在nano编辑器中填入：

```env
SLACK_BOT_TOKEN=xoxb-your-token-here
SLACK_SIGNING_SECRET=your-signing-secret
AI_MODEL_PROVIDER=openai
OPENAI_API_KEY=your-openai-key
```

按 `Ctrl+X`，然后 `Y`，然后 `Enter` 保存。

#### 步骤4：创建systemd服务

```bash
nano /etc/systemd/system/slack-ai-assistant.service
```

填入：

```ini
[Unit]
Description=Slack AI Assistant
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/apps/your-repo/slack_integration
Environment="PATH=/opt/apps/your-repo/slack_integration/venv/bin"
ExecStart=/opt/apps/your-repo/slack_integration/venv/bin/gunicorn -w 4 -b 0.0.0.0:3000 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

启动服务：

```bash
systemctl daemon-reload
systemctl start slack-ai-assistant
systemctl enable slack-ai-assistant
systemctl status slack-ai-assistant
```

#### 步骤5：配置Nginx反向代理

```bash
nano /etc/nginx/sites-available/slack-ai-assistant
```

填入（假设您有域名 `bot.yourdomain.com`）：

```nginx
server {
    listen 80;
    server_name bot.yourdomain.com;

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
ln -s /etc/nginx/sites-available/slack-ai-assistant /etc/nginx/sites-enabled/
nginx -t
systemctl reload nginx
```

#### 步骤6：配置SSL证书

```bash
# 确保域名已解析到服务器IP
# 然后运行：
certbot --nginx -d bot.yourdomain.com
```

按提示操作，选择自动重定向HTTP到HTTPS。

#### 步骤7：配置防火墙

```bash
# 允许SSH、HTTP、HTTPS
ufw allow 22
ufw allow 80
ufw allow 443
ufw enable
```

#### 步骤8：配置Slack事件订阅

1. 回到 https://api.slack.com/apps
2. 选择 "Demo App"
3. 进入 "Event Subscriptions"
4. 在 "Request URL" 填入：`https://bot.yourdomain.com/slack/events`
5. 等待验证
6. 添加事件：`message.im`, `app_mention`
7. 保存

**完成！**

---

### 方案C：使用Docker部署

如果您熟悉Docker，可以使用Docker部署：

```bash
cd slack_integration

# 构建镜像
docker build -t slack-ai-assistant .

# 运行容器
docker run -d \
  --name slack-ai-assistant \
  -p 3000:3000 \
  -e SLACK_BOT_TOKEN=xoxb-your-token-here \
  -e SLACK_SIGNING_SECRET=your-secret \
  -e AI_MODEL_PROVIDER=openai \
  -e OPENAI_API_KEY=your-key \
  --restart always \
  slack-ai-assistant

# 或使用docker-compose
docker-compose up -d
```

---

## 4. 测试和验证

### 4.1 检查服务器状态

访问健康检查端点：

```bash
curl https://your-domain.com/health
```

应该返回：

```json
{"status":"ok","message":"Slack AI助理正在运行"}
```

### 4.2 在Slack中测试

1. 在Slack中找到您的应用（Demo App / Small-Weibo）
2. 点击应用名称，打开与它的私信对话
3. 发送消息："你好"
4. 等待AI回复（可能需要几秒钟）

### 4.3 查看日志

**Railway：**
- 在Railway项目页面点击 "Deployments" 查看实时日志

**服务器：**

```bash
# 查看服务状态
systemctl status slack-ai-assistant

# 查看最近日志
journalctl -u slack-ai-assistant -n 100 -f
```

---

## 5. 常见问题

### Q1: Slack事件URL验证失败

**症状：** 在Slack配置Event Subscriptions时，URL验证失败显示红色X

**解决方案：**

1. 确认服务器正在运行：
   ```bash
   curl https://your-domain.com/health
   ```

2. 检查服务器日志是否收到验证请求：
   ```bash
   journalctl -u slack-ai-assistant -n 50
   ```

3. 确保URL是HTTPS（Slack要求）

4. 检查防火墙是否阻止了请求

### Q2: 机器人不响应消息

**排查步骤：**

1. 确认事件订阅已配置并验证成功
2. 确认已订阅 `message.im` 事件
3. 检查服务器日志：
   ```bash
   journalctl -u slack-ai-assistant -f
   ```
4. 在Slack中发送消息时，日志应该显示：
   ```
   INFO:收到来自用户 U0BDV9C83ND 的消息: 你好
   ```

5. 如果没有日志，检查Slack的 "Event Subscriptions" 状态

### Q3: AI回复错误或很慢

**可能原因：**

1. **API密钥无效**
   - 检查 `.env` 中的API密钥是否正确
   - 验证API密钥是否有额度

2. **网络问题（国内服务器）**
   - OpenAI API在国内可能被墙
   - 解决方案：使用代理或国内AI服务

3. **模型超时**
   - 增加Gunicorn超时时间：
     ```bash
     gunicorn -w 4 -b 0.0.0.0:3000 --timeout 120 app:app
     ```

### Q4: 如何使用国内AI服务？

如果无法访问OpenAI或Anthropic，可以使用国内AI服务：

**支持的国内AI服务：**
- 阿里云通义千问
- 百度文心一言
- 智谱AI (ChatGLM)
- 腾讯混元

**修改代码：**

编辑 `app.py`，添加国内AI服务的支持。例如使用通义千问：

```python
# 在文件顶部添加
import dashscope

# 在generate_ai_response函数中添加
elif AI_MODEL_PROVIDER == "qwen":
    response = dashscope.Generation.call(
        model='qwen-turbo',
        prompt=user_message,
        history=history
    )
    ai_response = response.output.text
```

然后在 `.env` 中设置：

```env
AI_MODEL_PROVIDER=qwen
DASHSCOPE_API_KEY=your-qwen-api-key
```

### Q5: 如何查看详细错误？

**启用调试模式：**

编辑 `app.py`，将：

```python
app.run(host="0.0.0.0", port=3000, debug=True)
```

改为：

```python
app.run(host="0.0.0.0", port=3000, debug=True)
logging.getLogger().setLevel(logging.DEBUG)
```

重启服务：

```bash
systemctl restart slack-ai-assistant
```

### Q6: 如何更新代码？

**Railway：**
1. 推送代码到GitHub
2. Railway会自动检测并重新部署

**服务器：**

```bash
cd /opt/apps/your-repo
git pull
cd slack_integration
source venv/bin/activate
pip install -r requirements.txt
systemctl restart slack-ai-assistant
```

---

## 6. 维护和监控

### 6.1 定期检查

建议每周检查：

1. 服务器磁盘空间
2. 日志文件大小
3. API使用量和成本
4. SSL证书有效期

### 6.2 日志轮转

防止日志文件过大：

```bash
nano /etc/logrotate.d/slack-ai-assistant
```

填入：

```
/var/log/slack-ai-assistant/*.log {
    daily
    rotate 7
    compress
    missingok
    notifempty
}
```

### 6.3 监控脚本

创建简单的监控脚本：

```bash
nano /root/check-slack-bot.sh
```

填入：

```bash
#!/bin/bash

# 检查服务是否运行
if ! systemctl is-active --quiet slack-ai-assistant; then
    echo "Slack AI Assistant服务已停止，正在重启..."
    systemctl start slack-ai-assistant
    echo "服务已重启"
fi

# 检查健康端点
if ! curl -f http://localhost:3000/health > /dev/null 2>&1; then
    echo "健康检查失败，正在重启服务..."
    systemctl restart slack-ai-assistant
fi
```

设置定时任务：

```bash
chmod +x /root/check-slack-bot.sh
crontab -e
```

添加：

```
*/5 * * * * /root/check-slack-bot.sh >> /var/log/bot-monitor.log 2>&1
```

---

## 7. 下一步优化

部署成功后，可以考虑：

1. **添加数据库**
   - 使用PostgreSQL或Redis存储对话历史
   - 实现跨会话的上下文记忆

2. **增强功能**
   - 添加图片生成（DALL-E, Midjourney）
   - 集成文档搜索
   - 添加工作流自动化

3. **提升用户体验**
   - 使用Slack Block Kit美化消息格式
   - 添加交互式按钮和菜单
   - 实现多语言支持

4. **性能优化**
   - 实现消息队列（Redis Queue）
   - 添加缓存层
   - 使用异步处理

---

## 需要帮助？

如果在部署过程中遇到问题：

1. 查看服务器日志获取错误信息
2. 检查Slack应用配置是否正确
3. 验证所有环境变量是否设置正确
4. 确认网络连接正常（特别是AI API访问）

祝部署顺利！🎉
