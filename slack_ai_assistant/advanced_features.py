"""
高级功能示例
展示如何扩展Slack AI助理的功能
"""

import os
import json
from typing import List, Dict
from datetime import datetime
import sqlite3

# ==========================================
# 1. 对话历史持久化（使用SQLite）
# ==========================================

class ConversationStore:
    """使用SQLite存储对话历史"""
    
    def __init__(self, db_path="conversations.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """初始化数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_user_id 
            ON conversations(user_id)
        """)
        
        conn.commit()
        conn.close()
    
    def add_message(self, user_id: str, role: str, content: str):
        """添加消息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            "INSERT INTO conversations (user_id, role, content) VALUES (?, ?, ?)",
            (user_id, role, content)
        )
        
        conn.commit()
        conn.close()
    
    def get_history(self, user_id: str, limit: int = 20) -> List[Dict]:
        """获取历史消息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            """
            SELECT role, content, timestamp 
            FROM conversations 
            WHERE user_id = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
            """,
            (user_id, limit)
        )
        
        rows = cursor.fetchall()
        conn.close()
        
        # 反转顺序（最旧的在前）
        messages = [
            {"role": row[0], "content": row[1], "timestamp": row[2]}
            for row in reversed(rows)
        ]
        
        return messages
    
    def clear_history(self, user_id: str):
        """清空历史"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
        
        conn.commit()
        conn.close()

# 使用示例：
# store = ConversationStore()
# store.add_message("U12345", "user", "Hello")
# history = store.get_history("U12345")

# ==========================================
# 2. 文件处理功能
# ==========================================

def handle_file_upload(event, slack_client):
    """处理用户上传的文件"""
    try:
        # 获取文件信息
        file_id = event.get("file", {}).get("id")
        
        if not file_id:
            return
        
        # 获取文件详情
        file_info = slack_client.files_info(file=file_id)
        file_data = file_info["file"]
        
        file_type = file_data.get("filetype")
        file_name = file_data.get("name")
        file_url = file_data.get("url_private")
        
        # 根据文件类型处理
        if file_type in ["txt", "py", "js", "md"]:
            # 下载并读取文本文件
            import requests
            headers = {"Authorization": f"Bearer {os.environ.get('SLACK_BOT_TOKEN')}"}
            response = requests.get(file_url, headers=headers)
            content = response.text
            
            # 可以将文件内容作为上下文发送给AI
            return f"我看到你发送了文件 {file_name}，内容如下：\n\n{content[:500]}..."
        
        elif file_type in ["jpg", "png", "gif"]:
            return f"我看到你发送了图片 {file_name}。目前我还不能直接分析图片，但我可以帮你描述如何处理图片。"
        
        else:
            return f"我看到你发送了文件 {file_name} ({file_type})。"
    
    except Exception as e:
        print(f"处理文件失败: {str(e)}")
        return "抱歉，我无法处理这个文件。"

# ==========================================
# 3. 自定义命令系统
# ==========================================

class CommandHandler:
    """自定义命令处理器"""
    
    def __init__(self):
        self.commands = {}
    
    def register(self, command: str, handler):
        """注册命令"""
        self.commands[command] = handler
    
    def handle(self, text: str, context: Dict) -> str:
        """处理命令"""
        text = text.strip()
        
        # 检查是否是命令（以/开头）
        if not text.startswith("/"):
            return None
        
        parts = text.split(maxsplit=1)
        command = parts[0]
        args = parts[1] if len(parts) > 1 else ""
        
        handler = self.commands.get(command)
        if handler:
            return handler(args, context)
        
        return f"未知命令: {command}"

# 命令示例
def cmd_help(args, context):
    """帮助命令"""
    return """
可用命令：
/help - 显示此帮助
/clear - 清空对话历史
/status - 查看状态
/model [名称] - 切换AI模型
/summarize - 总结当前对话
"""

def cmd_model(args, context):
    """切换模型命令"""
    available_models = ["gpt-4", "gpt-3.5-turbo", "claude-3-opus-20240229"]
    
    if not args:
        current = context.get("current_model", "未知")
        return f"当前模型: {current}\n可用模型: {', '.join(available_models)}"
    
    if args in available_models:
        # 这里需要实现模型切换逻辑
        return f"✅ 已切换到模型: {args}"
    else:
        return f"❌ 不支持的模型: {args}"

def cmd_summarize(args, context):
    """总结对话命令"""
    # 获取对话历史
    history = context.get("history", [])
    
    if len(history) < 2:
        return "对话历史太短，无法总结。"
    
    # 构造总结提示
    summary_prompt = {
        "role": "user",
        "content": "请用3-5句话总结以上对话的主要内容。"
    }
    
    # 调用AI生成总结
    # 这里需要实现AI调用逻辑
    return "对话总结功能开发中..."

# 使用示例：
# cmd_handler = CommandHandler()
# cmd_handler.register("/help", cmd_help)
# cmd_handler.register("/model", cmd_model)
# cmd_handler.register("/summarize", cmd_summarize)
#
# result = cmd_handler.handle("/help", {})

# ==========================================
# 4. 智能上下文管理
# ==========================================

class ContextManager:
    """智能管理对话上下文"""
    
    def __init__(self, max_tokens: int = 3000):
        self.max_tokens = max_tokens
    
    def estimate_tokens(self, text: str) -> int:
        """估算token数量（粗略估计）"""
        # 英文：约4个字符=1个token
        # 中文：约1.5个字符=1个token
        chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        other_chars = len(text) - chinese_chars
        
        return int(chinese_chars / 1.5 + other_chars / 4)
    
    def optimize_messages(self, messages: List[Dict]) -> List[Dict]:
        """优化消息列表，保持在token限制内"""
        # 系统消息总是保留
        system_messages = [msg for msg in messages if msg["role"] == "system"]
        conversation_messages = [msg for msg in messages if msg["role"] != "system"]
        
        # 计算总token数
        total_tokens = sum(
            self.estimate_tokens(msg["content"]) 
            for msg in messages
        )
        
        # 如果超过限制，移除最旧的消息
        while total_tokens > self.max_tokens and len(conversation_messages) > 2:
            removed = conversation_messages.pop(0)
            total_tokens -= self.estimate_tokens(removed["content"])
        
        return system_messages + conversation_messages

# ==========================================
# 5. 多语言支持
# ==========================================

def detect_language(text: str) -> str:
    """检测文本语言"""
    chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    total_chars = len(text)
    
    if chinese_chars / total_chars > 0.3:
        return "zh"
    else:
        return "en"

def get_system_prompt(language: str) -> str:
    """根据语言返回系统提示"""
    prompts = {
        "zh": "你是一个友好且专业的AI助手，通过Slack为用户提供帮助。请用中文回答问题，保持回答简洁明了。",
        "en": "You are a friendly and professional AI assistant helping users through Slack. Please provide concise and clear answers in English."
    }
    return prompts.get(language, prompts["en"])

# ==========================================
# 6. 用户偏好设置
# ==========================================

class UserPreferences:
    """用户偏好设置"""
    
    def __init__(self, storage_path="user_prefs.json"):
        self.storage_path = storage_path
        self.prefs = self._load()
    
    def _load(self) -> Dict:
        """加载偏好设置"""
        if os.path.exists(self.storage_path):
            with open(self.storage_path, 'r') as f:
                return json.load(f)
        return {}
    
    def _save(self):
        """保存偏好设置"""
        with open(self.storage_path, 'w') as f:
            json.dump(self.prefs, f, indent=2)
    
    def get(self, user_id: str, key: str, default=None):
        """获取用户偏好"""
        return self.prefs.get(user_id, {}).get(key, default)
    
    def set(self, user_id: str, key: str, value):
        """设置用户偏好"""
        if user_id not in self.prefs:
            self.prefs[user_id] = {}
        
        self.prefs[user_id][key] = value
        self._save()

# 使用示例：
# prefs = UserPreferences()
# prefs.set("U12345", "preferred_model", "gpt-4")
# prefs.set("U12345", "language", "zh")
# model = prefs.get("U12345", "preferred_model", "gpt-3.5-turbo")

# ==========================================
# 7. 使用率统计
# ==========================================

class UsageTracker:
    """使用率跟踪"""
    
    def __init__(self, db_path="usage.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """初始化数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                model TEXT NOT NULL,
                tokens_input INTEGER NOT NULL,
                tokens_output INTEGER NOT NULL,
                cost REAL NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        conn.commit()
        conn.close()
    
    def log_usage(self, user_id: str, model: str, tokens_in: int, tokens_out: int):
        """记录使用情况"""
        # 计算成本（示例价格）
        prices = {
            "gpt-4": {"input": 0.03, "output": 0.06},
            "gpt-3.5-turbo": {"input": 0.001, "output": 0.002},
        }
        
        price = prices.get(model, {"input": 0, "output": 0})
        cost = (tokens_in / 1000 * price["input"]) + (tokens_out / 1000 * price["output"])
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            """
            INSERT INTO usage (user_id, model, tokens_input, tokens_output, cost)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, model, tokens_in, tokens_out, cost)
        )
        
        conn.commit()
        conn.close()
    
    def get_user_stats(self, user_id: str, days: int = 30) -> Dict:
        """获取用户统计"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            """
            SELECT 
                COUNT(*) as requests,
                SUM(tokens_input) as total_tokens_in,
                SUM(tokens_output) as total_tokens_out,
                SUM(cost) as total_cost
            FROM usage
            WHERE user_id = ?
            AND timestamp >= datetime('now', '-' || ? || ' days')
            """,
            (user_id, days)
        )
        
        row = cursor.fetchone()
        conn.close()
        
        return {
            "requests": row[0] or 0,
            "tokens_input": row[1] or 0,
            "tokens_output": row[2] or 0,
            "total_cost": row[3] or 0.0
        }

# ==========================================
# 8. 集成示例
# ==========================================

"""
如何将这些高级功能集成到主应用（app.py）：

1. 在app.py开头导入：
   from advanced_features import (
       ConversationStore, CommandHandler, ContextManager,
       UserPreferences, UsageTracker
   )

2. 初始化：
   conversation_store = ConversationStore()
   cmd_handler = CommandHandler()
   context_manager = ContextManager()
   user_prefs = UserPreferences()
   usage_tracker = UsageTracker()

3. 修改handle_message函数：
   - 使用conversation_store替代内存存储
   - 添加命令处理
   - 使用context_manager优化上下文
   - 记录使用情况

4. 添加新的路由来查看统计信息

完整示例请参考项目文档。
"""

if __name__ == "__main__":
    print("这是一个功能示例文件，不应直接运行。")
    print("请将需要的功能集成到app.py中。")
