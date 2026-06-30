# 部署指南

本指南将帮助您将Slack AI助理部署到生产环境。

## 部署方案对比

| 方案 | 难度 | 成本 | 推荐场景 |
|------|------|------|----------|
| Railway.app | ⭐ 最简单 | 免费/付费 | 快速上线，推荐首选 |
| Docker | ⭐⭐ 中等 | 服务器成本 | 自有服务器 |
| 云服务器 | ⭐⭐⭐ 较难 | 按需 | 完全控制 |

---

## 方案一：Railway.app 部署（推荐）

Railway是最简单的部署方式，几分钟即可完成。

### 步骤

1. **准备GitHub仓库**
   ```bash
   # 如果还没有推送到GitHub
   git add .
   git commit -m "添加Slack AI助理"
   git push origin cursor/slack-ai-assistant-integration-6952
   ```

2. **登录Railway**
   - 访问 https://railway.app
   - 使用GitHub账号登录

3. **创建新项目**
   - 点击 "New Project"
   - 选择 "Deploy from GitHub repo"
   - 选择您的仓库和分支

4. **配置环境变量**
   
   在Railway项目设置中添加以下变量：
   
   ```
   SLACK_BOT_TOKEN=xoxb-your-bot-token-here
   SLACK_SIGNING_SECRET=您的签名密钥
   OPENAI_API_KEY=您的OpenAI密钥
   AI_MODEL=gpt-4
   PORT=3000
   ```

5. **获取公网URL**
   - Railway会自动部署并生成一个URL，如：`https://your-app.railway.app`
   - 记下这个URL

6. **配置Slack事件订阅**
   - 访问 https://api.slack.com/apps
   - 选择您的应用
   - 进入 "Event Subscriptions"
   - 启用事件订阅
   - 请求URL填写：`https://your-app.railway.app/slack/events`
   - 保存更改

7. **测试**
   - 在Slack中给机器人发消息
   - 应该会收到AI响应

### Railway优势
- ✅ 自动HTTPS
- ✅ 自动部署
- ✅ 免费额度（每月$5）
- ✅ 简单的环境变量管理
- ✅ 自动域名

---

## 方案二：Docker部署

适合有自己服务器的用户。

### 前提条件
- 已安装Docker和Docker Compose
- 有公网IP或域名
- 已安装Nginx（用于反向代理）

### 步骤

1. **克隆代码到服务器**
   ```bash
   git clone https://github.com/WYHJWM/Agent_evaluation.git
   cd Agent_evaluation/slack_ai_assistant
   ```

2. **配置环境变量**
   ```bash
   cp .env.example .env
   nano .env  # 填入真实的密钥
   ```

3. **启动服务**
   ```bash
   docker-compose up -d
   ```

4. **配置Nginx反向代理**
   
   创建 `/etc/nginx/sites-available/slack-ai`:
   
   ```nginx
   server {
       listen 80;
       server_name your-domain.com;
   
       location / {
           proxy_pass http://localhost:3000;
           proxy_http_version 1.1;
           proxy_set_header Upgrade $http_upgrade;
           proxy_set_header Connection 'upgrade';
           proxy_set_header Host $host;
           proxy_cache_bypass $http_upgrade;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       }
   }
   ```
   
   启用配置：
   ```bash
   sudo ln -s /etc/nginx/sites-available/slack-ai /etc/nginx/sites-enabled/
   sudo nginx -t
   sudo systemctl reload nginx
   ```

5. **配置SSL（使用Let's Encrypt）**
   ```bash
   sudo apt install certbot python3-certbot-nginx
   sudo certbot --nginx -d your-domain.com
   ```

6. **在Slack中配置事件URL**
   - URL: `https://your-domain.com/slack/events`

---

## 方案三：云服务器直接部署

适合阿里云、腾讯云等云服务器用户。

### 步骤

1. **安装Python和依赖**
   ```bash
   # Ubuntu/Debian
   sudo apt update
   sudo apt install python3 python3-pip python3-venv nginx
   
   # CentOS/RHEL
   sudo yum install python3 python3-pip nginx
   ```

2. **创建应用目录**
   ```bash
   sudo mkdir -p /var/www/slack-ai
   cd /var/www/slack-ai
   ```

3. **克隆代码**
   ```bash
   sudo git clone https://github.com/WYHJWM/Agent_evaluation.git .
   cd slack_ai_assistant
   ```

4. **创建虚拟环境**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

5. **配置环境变量**
   ```bash
   cp .env.example .env
   nano .env  # 填入密钥
   ```

6. **创建systemd服务**
   
   创建 `/etc/systemd/system/slack-ai.service`:
   
   ```ini
   [Unit]
   Description=Slack AI Assistant
   After=network.target
   
   [Service]
   Type=simple
   User=www-data
   WorkingDirectory=/var/www/slack-ai/slack_ai_assistant
   Environment="PATH=/var/www/slack-ai/slack_ai_assistant/venv/bin"
   EnvironmentFile=/var/www/slack-ai/slack_ai_assistant/.env
   ExecStart=/var/www/slack-ai/slack_ai_assistant/venv/bin/gunicorn --bind 0.0.0.0:3000 --workers 2 app:app
   Restart=always
   
   [Install]
   WantedBy=multi-user.target
   ```
   
   启动服务：
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl start slack-ai
   sudo systemctl enable slack-ai
   sudo systemctl status slack-ai
   ```

7. **配置Nginx**（同方案二）

8. **配置防火墙**
   ```bash
   # Ubuntu
   sudo ufw allow 80
   sudo ufw allow 443
   
   # CentOS
   sudo firewall-cmd --permanent --add-service=http
   sudo firewall-cmd --permanent --add-service=https
   sudo firewall-cmd --reload
   ```

---

## 国内部署注意事项

### 1. API访问问题

如果OpenAI API无法访问，可以：

**方案A：使用代理**
```python
# 在app.py中添加
import os
os.environ['HTTP_PROXY'] = 'http://your-proxy:port'
os.environ['HTTPS_PROXY'] = 'http://your-proxy:port'
```

**方案B：使用中转API**
```python
# 修改app.py
openai.api_base = "https://your-proxy-api.com/v1"
```

**方案C：使用国内AI模型**
- 修改为使用智谱AI、通义千问等国内模型
- 需要修改`get_ai_response`函数

### 2. 域名备案

如果使用国内服务器，域名需要备案。未备案期间可以：
- 使用Railway等海外服务
- 使用服务器IP+端口（仅用于测试）

---

## 监控和维护

### 查看日志

**Railway:**
- 在Railway控制台点击 "View Logs"

**Docker:**
```bash
docker-compose logs -f
```

**systemd服务:**
```bash
sudo journalctl -u slack-ai -f
```

### 重启服务

**Railway:**
- 在控制台点击 "Restart"

**Docker:**
```bash
docker-compose restart
```

**systemd:**
```bash
sudo systemctl restart slack-ai
```

### 更新代码

```bash
git pull origin cursor/slack-ai-assistant-integration-6952
# Railway会自动重新部署
# Docker需要：docker-compose down && docker-compose up -d --build
# systemd需要：sudo systemctl restart slack-ai
```

---

## 成本估算

| 项目 | Railway | 云服务器 |
|------|---------|----------|
| 服务器 | $5/月（免费额度后） | $5-20/月 |
| 域名 | 免费 | $10/年 |
| SSL证书 | 免费 | 免费（Let's Encrypt） |
| OpenAI API | 按使用量 | 按使用量 |

---

## 故障排查

### 问题1：部署后无法访问
- 检查防火墙设置
- 确认端口是否被占用：`sudo lsof -i:3000`
- 查看应用日志

### 问题2：Slack验证失败
- 确认URL可公网访问
- 检查SLACK_SIGNING_SECRET是否正确
- 查看应用日志中的错误信息

### 问题3：AI响应慢
- 检查网络连接
- 考虑使用更快的模型（如gpt-3.5-turbo）
- 增加worker数量

---

## 下一步

部署完成后，您可以：

1. **自定义系统提示词**
   - 编辑`app.py`中的system消息
   - 根据需求调整AI的行为

2. **添加更多功能**
   - 支持文件上传
   - 添加多轮对话记忆
   - 集成知识库

3. **优化性能**
   - 使用Redis存储对话历史
   - 添加缓存机制
   - 实现异步处理

需要帮助？查看主README或创建Issue。
