"""
Slack AI助理集成服务器

这个应用实现了一个Slack AI助理，可以：
1. 接收Slack事件并自动响应
2. 使用AI模型生成回复
3. 支持多种AI模型(OpenAI, Claude等)
"""

import os
import json
import logging
from typing import Dict, Any
from flask import Flask, request, jsonify
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
import anthropic
import openai
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 初始化Flask应用
app = Flask(__name__)

# 配置
SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN")
SLACK_SIGNING_SECRET = os.environ.get("SLACK_SIGNING_SECRET")
AI_MODEL_PROVIDER = os.environ.get("AI_MODEL_PROVIDER", "openai")  # openai 或 anthropic
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

# 初始化Slack客户端
slack_client = WebClient(token=SLACK_BOT_TOKEN)

# 初始化AI客户端
if AI_MODEL_PROVIDER == "anthropic":
    ai_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
else:
    openai.api_key = OPENAI_API_KEY


class ConversationHistory:
    """管理对话历史"""
    
    def __init__(self):
        self.histories: Dict[str, list] = {}
    
    def add_message(self, channel_id: str, role: str, content: str):
        """添加消息到历史"""
        if channel_id not in self.histories:
            self.histories[channel_id] = []
        
        self.histories[channel_id].append({
            "role": role,
            "content": content
        })
        
        # 保持最近20条消息
        if len(self.histories[channel_id]) > 20:
            self.histories[channel_id] = self.histories[channel_id][-20:]
    
    def get_history(self, channel_id: str) -> list:
        """获取对话历史"""
        return self.histories.get(channel_id, [])
    
    def clear_history(self, channel_id: str):
        """清空对话历史"""
        if channel_id in self.histories:
            del self.histories[channel_id]


conversation_history = ConversationHistory()


def generate_ai_response(user_message: str, channel_id: str) -> str:
    """
    使用AI模型生成回复
    
    Args:
        user_message: 用户消息
        channel_id: 频道ID（用于获取对话历史）
    
    Returns:
        AI生成的回复
    """
    try:
        # 获取对话历史
        history = conversation_history.get_history(channel_id)
        
        if AI_MODEL_PROVIDER == "anthropic":
            # 使用Claude
            response = ai_client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=2000,
                system="你是一个友好、专业的AI助手，名字叫Small-Weibo。你在Slack中帮助用户解答问题。回答要简洁明了，富有帮助性。",
                messages=history + [{"role": "user", "content": user_message}]
            )
            ai_response = response.content[0].text
        else:
            # 使用OpenAI
            messages = [
                {"role": "system", "content": "你是一个友好、专业的AI助手，名字叫Small-Weibo。你在Slack中帮助用户解答问题。回答要简洁明了，富有帮助性。"}
            ] + history + [{"role": "user", "content": user_message}]
            
            response = openai.chat.completions.create(
                model="gpt-4",
                messages=messages,
                max_tokens=2000,
                temperature=0.7
            )
            ai_response = response.choices[0].message.content
        
        # 保存对话历史
        conversation_history.add_message(channel_id, "user", user_message)
        conversation_history.add_message(channel_id, "assistant", ai_response)
        
        return ai_response
    
    except Exception as e:
        logger.error(f"生成AI回复时出错: {e}")
        return f"抱歉，我遇到了一个错误: {str(e)}"


def handle_message_event(event: Dict[str, Any]):
    """
    处理消息事件
    
    Args:
        event: Slack事件数据
    """
    try:
        # 忽略机器人自己的消息
        if event.get("bot_id") or event.get("subtype") == "bot_message":
            return
        
        channel_id = event.get("channel")
        user_message = event.get("text", "")
        user_id = event.get("user")
        
        logger.info(f"收到来自用户 {user_id} 的消息: {user_message}")
        
        # 生成AI回复
        ai_response = generate_ai_response(user_message, channel_id)
        
        # 发送回复到Slack
        slack_client.chat_postMessage(
            channel=channel_id,
            text=ai_response
        )
        
        logger.info(f"已发送回复到频道 {channel_id}")
    
    except SlackApiError as e:
        logger.error(f"Slack API错误: {e.response['error']}")
    except Exception as e:
        logger.error(f"处理消息时出错: {e}")


@app.route("/health", methods=["GET"])
def health_check():
    """健康检查端点"""
    return jsonify({"status": "ok", "message": "Slack AI助理正在运行"}), 200


@app.route("/slack/events", methods=["POST"])
def slack_events():
    """
    处理Slack事件
    
    这个端点接收来自Slack的所有事件，包括消息、应用提及等
    """
    try:
        data = request.json
        
        # URL验证（Slack初次配置时会发送这个请求）
        if "challenge" in data:
            return jsonify({"challenge": data["challenge"]})
        
        # 处理事件
        event = data.get("event", {})
        event_type = event.get("type")
        
        logger.info(f"收到事件类型: {event_type}")
        
        # 处理消息事件
        if event_type == "message":
            handle_message_event(event)
        
        # 处理应用提及事件
        elif event_type == "app_mention":
            handle_message_event(event)
        
        return jsonify({"status": "ok"}), 200
    
    except Exception as e:
        logger.error(f"处理Slack事件时出错: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/slack/commands/clear", methods=["POST"])
def clear_history():
    """
    清除对话历史的Slash命令
    
    用户可以使用 /clear 命令清空与机器人的对话历史
    """
    try:
        data = request.form
        channel_id = data.get("channel_id")
        user_id = data.get("user_id")
        
        conversation_history.clear_history(channel_id)
        
        return jsonify({
            "response_type": "ephemeral",
            "text": "对话历史已清空！"
        })
    
    except Exception as e:
        logger.error(f"清除历史时出错: {e}")
        return jsonify({
            "response_type": "ephemeral",
            "text": f"清除历史时出错: {str(e)}"
        })


@app.route("/slack/interactive", methods=["POST"])
def interactive_endpoint():
    """
    处理交互式组件（按钮、菜单等）
    """
    try:
        payload = json.loads(request.form["payload"])
        action_type = payload.get("type")
        
        logger.info(f"收到交互事件: {action_type}")
        
        # 这里可以添加处理交互式组件的逻辑
        
        return jsonify({"status": "ok"}), 200
    
    except Exception as e:
        logger.error(f"处理交互事件时出错: {e}")
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    # 检查必需的环境变量
    if not SLACK_BOT_TOKEN:
        logger.error("错误: 未设置 SLACK_BOT_TOKEN 环境变量")
        exit(1)
    
    if AI_MODEL_PROVIDER == "anthropic" and not ANTHROPIC_API_KEY:
        logger.error("错误: 未设置 ANTHROPIC_API_KEY 环境变量")
        exit(1)
    
    if AI_MODEL_PROVIDER == "openai" and not OPENAI_API_KEY:
        logger.error("错误: 未设置 OPENAI_API_KEY 环境变量")
        exit(1)
    
    logger.info(f"启动Slack AI助理服务器，使用 {AI_MODEL_PROVIDER} 作为AI提供商")
    
    # 开发环境运行
    app.run(host="0.0.0.0", port=3000, debug=True)
