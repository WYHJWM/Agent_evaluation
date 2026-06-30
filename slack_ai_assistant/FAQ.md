# 常见问题解答（FAQ）

## 安装和配置

### Q1: 如何获取Slack Bot Token？

**答：**
1. 访问 https://api.slack.com/apps
2. 创建新应用或选择现有应用
3. 进入 "OAuth & Permissions"
4. 添加必需的Bot Token Scopes（见README）
5. 点击 "Install to Workspace"
6. 复制 "Bot User OAuth Token"（以`xoxb-`开头）

### Q2: 如何获取Slack Signing Secret？

**答：**
1. 在Slack应用设置页面
2. 进入 "Basic Information"
3. 在 "App Credentials" 部分找到 "Signing Secret"
4. 点击 "Show" 显示密钥

### Q3: 需要哪些Slack权限？

**答：**
必需的Bot Token Scopes：
- `chat:write` - 发送消息
- `im:write` - 发送私信
- `im:read` - 读取私信
- `im:history` - 查看私信历史
- `channels:read` - 访问频道信息
- `users:read` - 读取用户信息

### Q4: 如何选择AI模型？

**答：**

**OpenAI模型：**
- `gpt-4` - 最强能力，成本较高（推荐）
- `gpt-3.5-turbo` - 速度快，成本低
- `gpt-4-turbo` - 平衡性能和成本

**Anthropic模型：**
- `claude-3-opus-20240229` - 最强能力
- `claude-3-sonnet-20240229` - 平衡性能和成本
- `claude-3-haiku-20240307` - 最快速度

通过`AI_MODEL`环境变量设置。

---

## 部署问题

### Q5: Railway部署失败怎么办？

**答：**
1. 检查`requirements.txt`中的依赖版本
2. 查看Railway的构建日志
3. 确认环境变量已正确设置
4. 检查Python版本（需要3.9+）

### Q6: Docker启动失败？

**答：**
```bash
# 检查容器状态
docker-compose ps

# 查看日志
docker-compose logs

# 常见问题：
# 1. 端口被占用 - 修改docker-compose.yml中的端口
# 2. 环境变量未设置 - 检查.env文件
# 3. 网络问题 - 检查Docker网络配置
```

### Q7: 如何使用ngrok进行本地测试？

**答：**
```bash
# 1. 安装ngrok
# 下载：https://ngrok.com/download

# 2. 启动应用
python app.py

# 3. 在另一个终端启动ngrok
ngrok http 3000

# 4. 复制ngrok提供的HTTPS URL
# 例如：https://abc123.ngrok.io

# 5. 在Slack应用设置中使用这个URL
# 事件URL：https://abc123.ngrok.io/slack/events
```

---

## Slack集成问题

### Q8: Slack事件URL验证失败

**答：**

**可能原因和解决方案：**

1. **应用未运行**
   ```bash
   # 检查应用是否运行
   curl http://localhost:3000/health
   ```

2. **URL不可访问**
   - 确保URL可以从公网访问
   - 检查防火墙设置
   - 如果使用ngrok，确保ngrok正在运行

3. **HTTPS问题**
   - Slack要求HTTPS URL
   - Railway和ngrok自动提供HTTPS
   - 自己服务器需要配置SSL证书

4. **签名验证失败**
   - 检查`SLACK_SIGNING_SECRET`是否正确
   - 确保没有多余的空格

### Q9: 机器人不响应消息

**答：**

**检查清单：**

1. **确认事件订阅已启用**
   - Slack应用设置 → Event Subscriptions
   - 确认已订阅`message.im`事件

2. **检查Bot已添加到工作区**
   - 在Slack中搜索您的Bot
   - 如果找不到，重新安装应用

3. **查看应用日志**
   ```bash
   # 应该看到接收到的事件
   # 如果没有，说明Slack没有发送事件
   ```

4. **检查Bot是否发送了自己的消息**
   - 应用会忽略自己发送的消息
   - 确保从真实用户账号发送消息

### Q10: 收到重复响应

**答：**

这通常是因为：
1. 同一事件被处理多次
2. 应用的多个实例在运行

**解决方案：**
```python
# 在app.py中添加事件去重
processed_events = set()

@app.route("/slack/events", methods=["POST"])
def slack_events():
    data = request.json
    event_id = data.get("event_id")
    
    if event_id in processed_events:
        return jsonify({"ok": True})
    
    processed_events.add(event_id)
    # 处理事件...
```

---

## AI响应问题

### Q11: AI响应很慢

**答：**

**优化建议：**

1. **使用更快的模型**
   ```bash
   # .env文件
   AI_MODEL=gpt-3.5-turbo  # 比gpt-4快3-5倍
   ```

2. **减少历史消息数量**
   ```bash
   MAX_HISTORY=10  # 默认20
   ```

3. **使用异步处理**
   - 考虑使用Celery等任务队列
   - 立即响应用户，后台处理AI请求

4. **添加"正在思考"提示**
   ```python
   # 在handle_message中
   slack_client.chat_postMessage(
       channel=channel,
       text="🤔 正在思考..."
   )
   ```

### Q12: AI给出的答案不准确

**答：**

**改进策略：**

1. **优化系统提示词**
   ```python
   # 在get_conversation_messages中修改
   messages.append({
       "role": "system",
       "content": "你是一个专业的技术支持助手，专门帮助开发者解决编程问题。"
   })
   ```

2. **增加上下文**
   ```bash
   MAX_HISTORY=30  # 增加历史消息数量
   ```

3. **使用更强大的模型**
   ```bash
   AI_MODEL=gpt-4  # 或 claude-3-opus-20240229
   ```

### Q13: API调用失败

**答：**

**常见错误和解决方案：**

1. **API密钥无效**
   ```bash
   # 检查密钥格式
   # OpenAI: sk-...
   # Anthropic: sk-ant-...
   ```

2. **配额不足**
   - 检查OpenAI或Anthropic账户余额
   - 查看使用限制

3. **网络问题**
   - 国内访问OpenAI可能需要代理
   - 考虑使用国内AI服务

4. **速率限制**
   ```python
   # 添加重试逻辑
   import time
   from openai import RateLimitError
   
   try:
       response = openai.chat.completions.create(...)
   except RateLimitError:
       time.sleep(60)  # 等待1分钟后重试
   ```

---

## 安全和隐私

### Q14: 如何保护API密钥安全？

**答：**

1. **不要提交到Git**
   ```bash
   # 确保.env在.gitignore中
   echo ".env" >> .gitignore
   ```

2. **使用环境变量**
   - Railway: 在项目设置中添加
   - Docker: 使用.env文件
   - 云服务器: 使用系统环境变量或密钥管理服务

3. **定期轮换密钥**
   - 至少每3-6个月更换一次
   - 如果怀疑泄露，立即更换

4. **限制权限**
   - Slack Bot只给必需的权限
   - API密钥设置使用限制

### Q15: 对话历史会被保存吗？

**答：**

当前实现将对话历史存储在内存中：
- 应用重启后会丢失
- 不会写入磁盘
- 不会发送给第三方

如果需要持久化存储：
```python
# 使用Redis
import redis
r = redis.Redis(host='localhost', port=6379, db=0)

# 存储
r.set(f"history:{user_id}", json.dumps(messages))

# 读取
messages = json.loads(r.get(f"history:{user_id}"))
```

### Q16: AI会学习我们的对话吗？

**答：**

根据OpenAI和Anthropic的API政策：
- ✅ API调用不会用于训练模型（截至2024年）
- ✅ 对话数据不会被保留超过30天
- ✅ 可以选择不参与数据收集

但是：
- ⚠️ 不要分享敏感信息（密码、密钥等）
- ⚠️ 遵守公司数据安全政策

---

## 性能和扩展

### Q17: 如何处理大量并发请求？

**答：**

1. **增加worker数量**
   ```bash
   # gunicorn
   gunicorn --workers 4 app:app
   ```

2. **使用Redis存储会话**
   - 避免内存占用过大
   - 支持多实例部署

3. **添加负载均衡**
   - 使用Nginx负载均衡
   - 部署多个应用实例

4. **实现请求队列**
   - 使用Celery处理AI请求
   - 避免阻塞HTTP请求

### Q18: 可以支持多个Slack工作区吗？

**答：**

可以，有两种方式：

**方式1：部署多个实例**
- 每个工作区部署一个独立实例
- 简单但成本较高

**方式2：修改代码支持多租户**
```python
# 需要修改app.py
# 1. 存储多个workspace的token
WORKSPACE_TOKENS = {
    "workspace1": "xoxb-...",
    "workspace2": "xoxb-...",
}

# 2. 根据请求识别workspace
# 3. 使用对应的token响应
```

### Q19: 如何添加自定义功能？

**答：**

查看`advanced_features.py`中的示例，包括：
- 文件处理
- 数据库集成
- 自定义命令
- Webhook集成

---

## 成本问题

### Q20: 运行成本大概多少？

**答：**

**服务器成本：**
- Railway: 前$5免费，之后约$5-10/月
- 云服务器: $5-20/月

**AI API成本（估算）：**
- GPT-4: $0.03/1K tokens输入，$0.06/1K tokens输出
- GPT-3.5: $0.001/1K tokens
- Claude: 类似定价

**示例：**
- 10用户，每天各10条消息
- 使用GPT-3.5-turbo
- 预计成本：< $5/月

### Q21: 如何降低成本？

**答：**

1. **使用便宜的模型**
   - gpt-3.5-turbo比gpt-4便宜10-20倍
   
2. **限制历史消息**
   ```bash
   MAX_HISTORY=10
   ```

3. **添加缓存**
   ```python
   # 缓存相似问题的答案
   ```

4. **设置使用限制**
   ```python
   # 每用户每天最多X条消息
   # 添加速率限制
   ```

---

## 其他问题

### Q22: 可以集成到微信/钉钉吗？

**答：**

可以，需要修改：
1. 事件接收逻辑
2. 消息发送API
3. 认证方式

基本的AI处理逻辑可以复用。

### Q23: 支持语音消息吗？

**答：**

当前不支持，但可以添加：
1. 使用Slack的文件上传事件接收语音
2. 使用Whisper API转文字
3. 将文字发送给AI
4. 返回文字响应（或使用TTS转语音）

### Q24: 如何更新到最新版本？

**答：**

```bash
# 1. 拉取最新代码
git pull origin cursor/slack-ai-assistant-integration-6952

# 2. 更新依赖
pip install -r requirements.txt --upgrade

# 3. 重启服务
# Railway: 自动重启
# Docker: docker-compose restart
# systemd: sudo systemctl restart slack-ai
```

---

还有其他问题？

- 查看[README.md](README.md)
- 查看[DEPLOY.md](DEPLOY.md)
- 创建GitHub Issue
- 加入Slack社区
