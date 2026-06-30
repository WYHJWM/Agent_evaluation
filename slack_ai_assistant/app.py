#!/usr/bin/env python3
"""
Slack AI 助理集成应用
支持OpenAI和Anthropic模型的Slack机器人
"""

import os
import logging
from flask import Flask, request, jsonify
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
import openai
from anthropic import Anthropic
from collections import defaultdict
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 初始化Flask应用
app = Flask(__name__)

# 从环境变量获取配置
SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN")
SLACK_SIGNING_SECRET = os.environ.get("SLACK_SIGNING_SECRET")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
AI_MODEL = os.environ.get("AI_MODEL", "gpt-4")  # 默认使用GPT-4
MAX_HISTORY = int(os.environ.get("MAX_HISTORY", "20"))  # 保留的历史消息数量

# 初始化Slack客户端
slack_client = WebClient(token=SLACK_BOT_TOKEN)

# 初始化AI客户端
if OPENAI_API_KEY:
    openai.api_key = OPENAI_API_KEY
    
if ANTHROPIC_API_KEY:
    anthropic_client = Anthropic(api_key=ANTHROPIC_API_KEY)

# 对话历史存储 {user_id: [messages]}
conversation_history = defaultdict(list)

def get_ai_response(messages, model=None):
    """
    根据配置的模型调用相应的AI API
    """
    if model is None:
        model = AI_MODEL
    
    try:
        if model.startswith("gpt"):
            # 使用OpenAI
            if not OPENAI_API_KEY:
                return "错误：未配置OpenAI API密钥"
            
            response = openai.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=1000,
                temperature=0.7
            )
            return response.choices[0].message.content
            
        elif model.startswith("claude"):
            # 使用Anthropic Claude
            if not ANTHROPIC_API_KEY:
                return "错误：未配置Anthropic API密钥"
            
            # 转换消息格式
            system_message = ""
            claude_messages = []
            
            for msg in messages:
                if msg["role"] == "system":
                    system_message = msg["content"]
                else:
                    claude_messages.append({
                        "role": msg["role"],
                        "content": msg["content"]
                    })
            
            response = anthropic_client.messages.create(
                model=model,
                max_tokens=1000,
                system=system_message,
                messages=claude_messages
            )
            return response.content[0].text
            
        else:
            return f"错误：不支持的模型 {model}"
            
    except Exception as e:
        logger.error(f"AI API调用失败: {str(e)}")
        return f"抱歉，AI服务暂时不可用：{str(e)}"

def add_to_history(user_id, role, content):
    """
    添加消息到对话历史
    """
    conversation_history[user_id].append({
        "role": role,
        "content": content,
        "timestamp": datetime.now().isoformat()
    })
    
    # 保持历史记录在合理范围内
    if len(conversation_history[user_id]) > MAX_HISTORY * 2:
        # 保留系统消息和最近的消息
        system_messages = [msg for msg in conversation_history[user_id] if msg["role"] == "system"]
        recent_messages = [msg for msg in conversation_history[user_id] if msg["role"] != "system"][-MAX_HISTORY:]
        conversation_history[user_id] = system_messages + recent_messages

def get_conversation_messages(user_id):
    """
    获取用于AI调用的消息格式
    """
    messages = []
    
    # 添加系统提示
    messages.append({
        "role": "system",
        "content": "你是一个友好且专业的AI助手，通过Slack为用户提供帮助。请用中文回答问题，保持回答简洁明了。"
    })
    
    # 添加历史消息
    for msg in conversation_history[user_id]:
        if msg["role"] in ["user", "assistant"]:
            messages.append({
                "role": msg["role"],
                "content": msg["content"]
            })
    
    return messages

@app.route("/slack/events", methods=["POST"])
def slack_events():
    """
    处理Slack事件
    """
    try:
        data = request.json
        
        # URL验证
        if "challenge" in data:
            return jsonify({"challenge": data["challenge"]})
        
        # 处理事件
        event = data.get("event", {})
        event_type = event.get("type")
        
        # 忽略机器人自己的消息
        if event.get("bot_id"):
            return jsonify({"ok": True})
        
        # 处理消息事件
        if event_type == "message":
            handle_message(event)
        
        return jsonify({"ok": True})
        
    except Exception as e:
        logger.error(f"处理Slack事件失败: {str(e)}")
        return jsonify({"error": str(e)}), 500

def handle_message(event):
    """
    处理消息事件
    """
    try:
        user_id = event.get("user")
        channel = event.get("channel")
        text = event.get("text", "").strip()
        
        if not text:
            return
        
        # 检查是否是命令
        if text.lower() == "/clear":
            conversation_history[user_id] = []
            slack_client.chat_postMessage(
                channel=channel,
                text="✅ 对话历史已清空"
            )
            return
        
        # 添加用户消息到历史
        add_to_history(user_id, "user", text)
        
        # 获取AI响应
        messages = get_conversation_messages(user_id)
        ai_response = get_ai_response(messages)
        
        # 添加AI响应到历史
        add_to_history(user_id, "assistant", ai_response)
        
        # 发送响应
        slack_client.chat_postMessage(
            channel=channel,
            text=ai_response
        )
        
    except SlackApiError as e:
        logger.error(f"Slack API错误: {e.response['error']}")
    except Exception as e:
        logger.error(f"处理消息失败: {str(e)}")

@app.route("/slack/commands", methods=["POST"])
def slack_commands():
    """
    处理Slack斜杠命令
    """
    try:
        command = request.form.get("command")
        user_id = request.form.get("user_id")
        text = request.form.get("text", "").strip()
        
        if command == "/clear":
            conversation_history[user_id] = []
            return jsonify({
                "response_type": "ephemeral",
                "text": "✅ 对话历史已清空"
            })
        
        elif command == "/status":
            history_count = len(conversation_history[user_id])
            model_info = AI_MODEL
            return jsonify({
                "response_type": "ephemeral",
                "text": f"📊 状态信息\n• 当前模型: {model_info}\n• 历史消息: {history_count}条"
            })
        
        return jsonify({
            "response_type": "ephemeral",
            "text": f"未知命令: {command}"
        })
        
    except Exception as e:
        logger.error(f"处理命令失败: {str(e)}")
        return jsonify({
            "response_type": "ephemeral",
            "text": f"❌ 命令处理失败: {str(e)}"
        }), 500

@app.route("/health", methods=["GET"])
def health():
    """
    健康检查端点
    """
    return jsonify({
        "status": "healthy",
        "model": AI_MODEL,
        "timestamp": datetime.now().isoformat()
    })

@app.route("/", methods=["GET"])
def index():
    """
    根路径
    """
    return jsonify({
        "name": "Slack AI Assistant",
        "version": "1.0.0",
        "status": "running"
    })

if __name__ == "__main__":
    # 检查必需的环境变量
    if not SLACK_BOT_TOKEN:
        logger.error("错误：未设置SLACK_BOT_TOKEN环境变量")
        exit(1)
    
    if not OPENAI_API_KEY and not ANTHROPIC_API_KEY:
        logger.error("错误：必须至少设置OPENAI_API_KEY或ANTHROPIC_API_KEY之一")
        exit(1)
    
    # 启动Flask应用
    port = int(os.environ.get("PORT", 3000))
    logger.info(f"启动Slack AI助理服务，端口: {port}")
    app.run(host="0.0.0.0", port=port, debug=False)
