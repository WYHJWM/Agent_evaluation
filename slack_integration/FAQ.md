# Slack AI助理 - 常见问题解答

## 目录

- [部署相关](#部署相关)
- [配置相关](#配置相关)
- [功能使用](#功能使用)
- [性能优化](#性能优化)
- [故障排查](#故障排查)

---

## 部署相关

### Q: 我应该选择哪种部署方式？

**推荐方案：**

| 情况 | 推荐方案 | 原因 |
|------|---------|------|
| 第一次部署/不熟悉服务器 | Railway.app | 最简单，无需服务器管理 |
| 有云服务器使用经验 | 阿里云/腾讯云 | 成本低，可控性强 |
| 熟悉Docker | Docker部署 | 环境隔离，易于迁移 |
| 企业级应用 | Kubernetes | 高可用，易扩展 |

### Q: Railway.app的免费额度够用吗？

**Railway免费额度：**
- 每月$5美元的免费额度
- 通常可以支持小规模使用（每天几十到一百条消息）
- 超出后按使用付费

**成本优化建议：**
- 使用较小的模型（如gpt-3.5-turbo而不是gpt-4）
- 减少对话历史长度
- 添加速率限制

### Q: 国内服务器无法访问OpenAI怎么办？

**解决方案：**

1. **使用代理**
   ```python
   # 在app.py中添加代理配置
   import openai
   openai.proxy = "http://your-proxy:port"
   ```

2. **使用国内AI服务**
   - 阿里云通义千问
   - 百度文心一言
   - 智谱AI ChatGLM
   - 腾讯混元

3. **使用API中转服务**
   - 有一些服务提供OpenAI API的国内中转
   - 注意安全性和合规性

### Q: 如何确保服务稳定运行？

**稳定性措施：**

1. **使用systemd自动重启**
   ```ini
   Restart=always
   RestartSec=10
   ```

2. **添加健康检查**
   ```bash
   */5 * * * * curl -f http://localhost:3000/health || systemctl restart slack-ai-assistant
   ```

3. **监控日志**
   ```bash
   journalctl -u slack-ai-assistant -f
   ```

4. **使用进程管理器**
   - PM2 (Node.js)
   - Supervisor (Python)
   - systemd (推荐)

---

## 配置相关

### Q: 如何更换AI模型？

**OpenAI模型：**

编辑 `app.py` 中的模型名称：

```python
response = openai.chat.completions.create(
    model="gpt-3.5-turbo",  # 或 "gpt-4", "gpt-4-turbo"
    messages=messages,
)
```

**Claude模型：**

```python
response = ai_client.messages.create(
    model="claude-3-5-sonnet-20241022",  # 或其他版本
    max_tokens=2000,
)
```

### Q: 如何调整对话历史长度？

编辑 `app.py` 中的 `ConversationHistory` 类：

```python
# 保持最近20条消息
if len(self.histories[channel_id]) > 20:
    self.histories[channel_id] = self.histories[channel_id][-20:]
```

改为您想要的数量，如：

```python
# 保持最近50条消息
if len(self.histories[channel_id]) > 50:
    self.histories[channel_id] = self.histories[channel_id][-50:]
```

**注意：** 更长的历史会增加API成本和响应时间。

### Q: 如何自定义AI的性格和行为？

编辑系统提示词：

```python
system_prompt = """
你是Small-Weibo，一个专业、友好且富有幽默感的AI助手。

你的特点：
- 回答简洁明了，避免冗长
- 使用友好的语气，偶尔加入轻松的比喻
- 对技术问题给出专业建议
- 承认自己的局限性

回答风格：
- 中文回答使用简体中文
- 代码使用Markdown格式
- 重要信息使用粗体
"""
```

### Q: 如何限制特定用户或频道？

添加访问控制：

```python
# 在app.py中添加
ALLOWED_USERS = ["U0BDV9C83ND", "U0BDBVBD8TH"]  # 允许的用户ID
ALLOWED_CHANNELS = ["C123456", "D234567"]  # 允许的频道ID

def handle_message_event(event: Dict[str, Any]):
    user_id = event.get("user")
    channel_id = event.get("channel")
    
    # 检查权限
    if user_id not in ALLOWED_USERS:
        return
    
    if channel_id not in ALLOWED_CHANNELS:
        return
    
    # 继续处理...
```

---

## 功能使用

### Q: 如何添加自定义命令？

**示例：添加 `/joke` 命令讲笑话**

1. 在Slack App配置中添加Slash Command
2. 在 `app.py` 中添加处理函数：

```python
@app.route("/slack/commands/joke", methods=["POST"])
def joke_command():
    jokes = [
        "为什么程序员总是混淆圣诞节和万圣节？因为 Oct 31 == Dec 25！",
        "程序员的血型是什么？O型，因为他们总是在Debug！",
    ]
    
    import random
    joke = random.choice(jokes)
    
    return jsonify({
        "response_type": "in_channel",  # 公开显示
        "text": joke
    })
```

### Q: 如何添加按钮和交互式消息？

使用Slack Block Kit：

```python
blocks = [
    {
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": "你想了解什么？"
        }
    },
    {
        "type": "actions",
        "elements": [
            {
                "type": "button",
                "text": {
                    "type": "plain_text",
                    "text": "AI技术"
                },
                "value": "ai_tech",
                "action_id": "button_ai"
            },
            {
                "type": "button",
                "text": {
                    "type": "plain_text",
                    "text": "编程"
                },
                "value": "programming",
                "action_id": "button_prog"
            }
        ]
    }
]

slack_client.chat_postMessage(
    channel=channel_id,
    text="选择一个主题",
    blocks=blocks
)
```

处理按钮点击：

```python
@app.route("/slack/interactive", methods=["POST"])
def interactive_endpoint():
    payload = json.loads(request.form["payload"])
    
    if payload["type"] == "block_actions":
        action = payload["actions"][0]
        action_id = action["action_id"]
        
        if action_id == "button_ai":
            # 处理AI技术按钮
            response_text = "AI技术包括机器学习、深度学习..."
        elif action_id == "button_prog":
            # 处理编程按钮
            response_text = "编程是..."
        
        # 更新原消息或发送新消息
        slack_client.chat_postMessage(
            channel=payload["channel"]["id"],
            text=response_text
        )
    
    return jsonify({"status": "ok"})
```

### Q: 如何实现文件上传和处理？

**接收文件：**

```python
@app.route("/slack/events", methods=["POST"])
def slack_events():
    event = data.get("event", {})
    
    if event.get("type") == "file_shared":
        file_id = event.get("file_id")
        
        # 获取文件信息
        file_info = slack_client.files_info(file=file_id)
        file_url = file_info["file"]["url_private"]
        
        # 下载文件
        headers = {"Authorization": f"Bearer {SLACK_BOT_TOKEN}"}
        response = requests.get(file_url, headers=headers)
        
        # 处理文件内容
        content = response.content
        
        # 处理并回复...
```

**上传文件：**

```python
# 上传文件到Slack
slack_client.files_upload_v2(
    channel=channel_id,
    file="path/to/file.txt",
    title="结果文件",
    initial_comment="这是处理结果"
)
```

---

## 性能优化

### Q: 如何提高响应速度？

**优化策略：**

1. **使用异步处理**
   ```python
   from flask import Flask
   import asyncio
   
   # 使用后台任务处理
   def process_in_background(message, channel):
       # 处理消息
       pass
   
   # 立即返回200
   threading.Thread(target=process_in_background, args=(msg, ch)).start()
   ```

2. **添加缓存**
   ```python
   from functools import lru_cache
   
   @lru_cache(maxsize=100)
   def get_common_response(question):
       # 缓存常见问题的回答
       pass
   ```

3. **使用更快的模型**
   - gpt-3.5-turbo 比 gpt-4 快3-5倍
   - claude-3-haiku 是最快的Claude模型

4. **减少对话历史长度**
   - 只保留最近10-15条消息

### Q: 如何处理高并发？

**并发优化：**

1. **增加Gunicorn worker数量**
   ```bash
   gunicorn -w 8 -b 0.0.0.0:3000 app:app
   ```

2. **使用消息队列**
   ```python
   from rq import Queue
   from redis import Redis
   
   redis_conn = Redis()
   q = Queue(connection=redis_conn)
   
   # 将任务加入队列
   q.enqueue(process_message, message, channel)
   ```

3. **使用Redis存储对话历史**
   ```python
   import redis
   
   redis_client = redis.Redis(host='localhost', port=6379)
   
   # 存储历史
   redis_client.setex(
       f"history:{channel_id}",
       3600,  # 1小时过期
       json.dumps(messages)
   )
   ```

### Q: 如何降低API成本？

**成本优化：**

1. **使用较小模型**
   - gpt-3.5-turbo: $0.0015/1K tokens
   - gpt-4: $0.03/1K tokens（20倍）

2. **减少token使用**
   - 限制对话历史长度
   - 使用简洁的系统提示词
   - 设置max_tokens限制

3. **实现缓存**
   - 缓存常见问题的回答
   - 使用Redis或内存缓存

4. **添加速率限制**
   ```python
   from flask_limiter import Limiter
   
   limiter = Limiter(app, key_func=lambda: request.json.get("event", {}).get("user"))
   
   @limiter.limit("10 per minute")
   @app.route("/slack/events", methods=["POST"])
   def slack_events():
       # ...
   ```

---

## 故障排查

### Q: 机器人收不到消息

**排查步骤：**

1. **检查事件订阅**
   - 进入Slack App配置
   - 查看 Event Subscriptions 是否启用
   - URL是否验证成功（绿色✓）

2. **检查权限**
   - `im:history` - 必需
   - `message.im` 事件 - 必需

3. **查看服务器日志**
   ```bash
   journalctl -u slack-ai-assistant -n 100 -f
   ```
   
   发送消息时应该看到日志

4. **测试端点**
   ```bash
   curl https://your-domain.com/health
   ```

### Q: AI回复很慢或超时

**可能原因和解决方案：**

1. **网络问题**
   - 使用代理或国内AI服务
   - 检查DNS解析

2. **模型选择**
   - 使用更快的模型
   - gpt-3.5-turbo 或 claude-haiku

3. **超时设置**
   ```python
   # 增加超时
   gunicorn -w 4 -b 0.0.0.0:3000 --timeout 120 app:app
   ```

4. **异步处理**
   - 立即返回确认
   - 后台处理并更新消息

### Q: 服务崩溃或自动重启

**排查崩溃：**

1. **查看崩溃日志**
   ```bash
   journalctl -u slack-ai-assistant -n 200
   ```

2. **常见原因：**
   - 内存不足：增加服务器内存
   - API密钥失效：检查密钥
   - 依赖冲突：重新安装依赖

3. **增加错误处理**
   ```python
   try:
       # 主要逻辑
       pass
   except Exception as e:
       logger.error(f"错误: {e}", exc_info=True)
       # 返回错误消息而不是崩溃
   ```

### Q: SSL证书问题

**Let's Encrypt证书配置：**

```bash
# 如果certbot失败，手动配置
certbot certonly --standalone -d your-domain.com

# 配置Nginx使用证书
nano /etc/nginx/sites-available/slack-ai-assistant
```

添加SSL配置：

```nginx
server {
    listen 443 ssl;
    server_name your-domain.com;
    
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    
    # ... rest of config
}
```

---

## 其他问题

### Q: 如何备份对话数据？

如果需要持久化对话历史：

```python
import json
import sqlite3

# 使用SQLite存储
conn = sqlite3.connect('conversations.db')
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS messages
             (channel_id TEXT, role TEXT, content TEXT, timestamp REAL)''')

def save_message(channel_id, role, content):
    c.execute("INSERT INTO messages VALUES (?, ?, ?, ?)",
              (channel_id, role, content, time.time()))
    conn.commit()
```

### Q: 如何迁移到新服务器？

**迁移步骤：**

1. 在新服务器上部署代码
2. 复制 `.env` 文件
3. 如果有数据库，导出并导入
4. 更新Slack的Event URL
5. 测试功能

### Q: 如何监控使用情况？

**添加使用统计：**

```python
import time
from collections import defaultdict

usage_stats = defaultdict(int)

def track_usage(user_id):
    usage_stats[user_id] += 1

@app.route("/stats", methods=["GET"])
def stats():
    return jsonify({
        "total_messages": sum(usage_stats.values()),
        "unique_users": len(usage_stats),
        "top_users": sorted(usage_stats.items(), key=lambda x: x[1], reverse=True)[:10]
    })
```

---

如有其他问题，请查看 README.md 或部署指南。
