"""
高级Slack AI助理 - 增强功能版本

包含：
- 富文本格式化（Slack Block Kit）
- 线程回复
- 反应表情
- 打字指示器
"""

from typing import Dict, Any, List
from slack_sdk.models.blocks import SectionBlock, DividerBlock, ContextBlock, HeaderBlock
from slack_sdk.models.blocks.basic_components import MarkdownTextObject


class SlackMessageFormatter:
    """Slack消息格式化器"""
    
    @staticmethod
    def format_ai_response(text: str, include_divider: bool = True) -> List[Dict]:
        """
        将AI响应格式化为Slack Block Kit格式
        
        Args:
            text: AI响应文本
            include_divider: 是否包含分隔线
        
        Returns:
            Slack blocks列表
        """
        blocks = []
        
        # 添加主要内容
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": text
            }
        })
        
        # 可选的分隔线
        if include_divider:
            blocks.append({"type": "divider"})
        
        # 添加小字提示
        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": "🤖 _由 Small-Weibo AI 生成_"
                }
            ]
        })
        
        return blocks
    
    @staticmethod
    def format_error(error_message: str) -> List[Dict]:
        """格式化错误消息"""
        return [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"⚠️ *出错了*\n{error_message}"
                }
            }
        ]
    
    @staticmethod
    def format_thinking() -> List[Dict]:
        """格式化"思考中"消息"""
        return [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "💭 _正在思考..._"
                }
            }
        ]


class MessageThreadHandler:
    """消息线程处理器"""
    
    def __init__(self, slack_client):
        self.slack_client = slack_client
    
    def reply_in_thread(self, channel: str, thread_ts: str, text: str, blocks: List[Dict] = None):
        """
        在线程中回复
        
        Args:
            channel: 频道ID
            thread_ts: 线程时间戳
            text: 回复文本
            blocks: 可选的Slack blocks
        """
        try:
            self.slack_client.chat_postMessage(
                channel=channel,
                thread_ts=thread_ts,
                text=text,
                blocks=blocks
            )
        except Exception as e:
            raise Exception(f"线程回复失败: {str(e)}")
    
    def add_reaction(self, channel: str, timestamp: str, emoji: str):
        """
        给消息添加表情反应
        
        Args:
            channel: 频道ID
            timestamp: 消息时间戳
            emoji: 表情名称（不含冒号）
        """
        try:
            self.slack_client.reactions_add(
                channel=channel,
                timestamp=timestamp,
                name=emoji
            )
        except Exception as e:
            # 如果表情已存在，忽略错误
            if "already_reacted" not in str(e):
                raise


class ConversationContext:
    """
    增强的对话上下文管理器
    
    支持：
    - 用户偏好存储
    - 对话主题跟踪
    - 多轮对话上下文
    """
    
    def __init__(self):
        self.contexts: Dict[str, Dict[str, Any]] = {}
    
    def get_context(self, user_id: str) -> Dict[str, Any]:
        """获取用户上下文"""
        if user_id not in self.contexts:
            self.contexts[user_id] = {
                "messages": [],
                "preferences": {},
                "current_topic": None,
                "metadata": {}
            }
        return self.contexts[user_id]
    
    def add_message(self, user_id: str, role: str, content: str):
        """添加消息到上下文"""
        context = self.get_context(user_id)
        context["messages"].append({
            "role": role,
            "content": content
        })
        
        # 保持最近30条消息
        if len(context["messages"]) > 30:
            context["messages"] = context["messages"][-30:]
    
    def set_preference(self, user_id: str, key: str, value: Any):
        """设置用户偏好"""
        context = self.get_context(user_id)
        context["preferences"][key] = value
    
    def get_preference(self, user_id: str, key: str, default=None):
        """获取用户偏好"""
        context = self.get_context(user_id)
        return context["preferences"].get(key, default)
    
    def set_topic(self, user_id: str, topic: str):
        """设置当前对话主题"""
        context = self.get_context(user_id)
        context["current_topic"] = topic
    
    def get_messages_for_ai(self, user_id: str) -> List[Dict[str, str]]:
        """获取用于AI的消息历史"""
        context = self.get_context(user_id)
        return context["messages"]
    
    def clear_context(self, user_id: str):
        """清空用户上下文"""
        if user_id in self.contexts:
            del self.contexts[user_id]


class CommandHandler:
    """命令处理器"""
    
    def __init__(self, slack_client, conversation_context):
        self.slack_client = slack_client
        self.context = conversation_context
    
    def handle_help_command(self, channel: str):
        """处理帮助命令"""
        help_text = """
🤖 *Small-Weibo AI 助手使用指南*

*基本功能：*
• 直接发送消息即可与AI对话
• 支持多轮对话，AI会记住上下文

*可用命令：*
• `/clear` - 清除对话历史
• `/help` - 显示此帮助信息
• `/status` - 查看机器人状态

*提示：*
• 消息会保留最近20-30条作为上下文
• 如果需要开始新话题，使用 `/clear` 清除历史
• 支持中英文对话
        """
        
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "🤖 Small-Weibo AI 助手"
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": help_text
                }
            }
        ]
        
        self.slack_client.chat_postMessage(
            channel=channel,
            text=help_text,
            blocks=blocks
        )
    
    def handle_status_command(self, channel: str):
        """处理状态命令"""
        status_text = """
✅ *机器人状态：正常运行*

*系统信息：*
• AI模型：已连接
• 响应时间：正常
• 版本：1.0.0
        """
        
        self.slack_client.chat_postMessage(
            channel=channel,
            text=status_text
        )


# 使用示例
if __name__ == "__main__":
    print("这个模块包含Slack AI助理的增强功能")
    print("请在app.py中导入并使用这些类")
