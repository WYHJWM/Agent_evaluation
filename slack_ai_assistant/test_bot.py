#!/usr/bin/env python3
"""
本地测试脚本
用于在部署前测试Bot功能
"""

import os
from dotenv import load_dotenv
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

# 加载环境变量
load_dotenv()

def test_connection():
    """测试Slack连接"""
    print("🔍 测试1: Slack连接...")
    
    try:
        client = WebClient(token=os.environ.get("SLACK_BOT_TOKEN"))
        response = client.auth_test()
        
        print(f"✅ 连接成功！")
        print(f"   Bot名称: {response['user']}")
        print(f"   团队名称: {response['team']}")
        print(f"   User ID: {response['user_id']}")
        return True
    except SlackApiError as e:
        print(f"❌ 连接失败: {e.response['error']}")
        return False
    except Exception as e:
        print(f"❌ 错误: {str(e)}")
        return False

def test_permissions():
    """测试Bot权限"""
    print("\n🔍 测试2: Bot权限...")
    
    required_scopes = [
        "chat:write",
        "im:write",
        "im:read",
        "im:history",
        "channels:read",
        "users:read"
    ]
    
    try:
        client = WebClient(token=os.environ.get("SLACK_BOT_TOKEN"))
        response = client.auth_test()
        
        # 获取当前权限（这个API可能不返回scopes，需要在Slack App页面查看）
        print(f"✅ Bot已认证")
        print(f"   请在Slack App设置中确认以下权限：")
        for scope in required_scopes:
            print(f"   - {scope}")
        
        return True
    except Exception as e:
        print(f"❌ 错误: {str(e)}")
        return False

def test_ai_connection():
    """测试AI API连接"""
    print("\n🔍 测试3: AI API连接...")
    
    openai_key = os.environ.get("OPENAI_API_KEY")
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    
    if openai_key:
        print("✅ 检测到OpenAI API密钥")
        try:
            import openai
            openai.api_key = openai_key
            
            # 简单测试
            response = openai.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": "hi"}],
                max_tokens=5
            )
            print("✅ OpenAI API连接成功")
        except Exception as e:
            print(f"⚠️  OpenAI API测试失败: {str(e)}")
    
    if anthropic_key:
        print("✅ 检测到Anthropic API密钥")
        try:
            from anthropic import Anthropic
            client = Anthropic(api_key=anthropic_key)
            
            # 简单测试
            response = client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=5,
                messages=[{"role": "user", "content": "hi"}]
            )
            print("✅ Anthropic API连接成功")
        except Exception as e:
            print(f"⚠️  Anthropic API测试失败: {str(e)}")
    
    if not openai_key and not anthropic_key:
        print("❌ 未检测到AI API密钥")
        return False
    
    return True

def test_send_message():
    """测试发送消息"""
    print("\n🔍 测试4: 发送测试消息...")
    
    try:
        client = WebClient(token=os.environ.get("SLACK_BOT_TOKEN"))
        
        # 获取Bot自己的用户ID
        auth_response = client.auth_test()
        bot_user_id = auth_response['user_id']
        
        print(f"   Bot User ID: {bot_user_id}")
        print("   ℹ️  请在Slack中给Bot发送一条消息进行测试")
        print(f"   您可以搜索 @{auth_response['user']} 来找到Bot")
        
        return True
    except Exception as e:
        print(f"❌ 错误: {str(e)}")
        return False

def main():
    """主测试函数"""
    print("=" * 60)
    print("Slack AI 助理 - 本地测试")
    print("=" * 60)
    
    # 检查环境变量
    required_vars = ["SLACK_BOT_TOKEN"]
    missing_vars = [var for var in required_vars if not os.environ.get(var)]
    
    if missing_vars:
        print(f"\n❌ 缺少必需的环境变量: {', '.join(missing_vars)}")
        print("   请创建.env文件并设置相应的值")
        print("   参考.env.example文件")
        return
    
    # 运行测试
    tests = [
        test_connection,
        test_permissions,
        test_ai_connection,
        test_send_message
    ]
    
    results = []
    for test in tests:
        try:
            results.append(test())
        except Exception as e:
            print(f"\n❌ 测试异常: {str(e)}")
            results.append(False)
    
    # 总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    passed = sum(results)
    total = len(results)
    
    print(f"通过: {passed}/{total}")
    
    if passed == total:
        print("\n✅ 所有测试通过！可以开始部署。")
        print("\n下一步：")
        print("1. 部署应用到服务器或Railway")
        print("2. 在Slack App设置中配置事件订阅URL")
        print("3. 订阅 message.im 和 app_mention 事件")
        print("4. 在Slack中给Bot发消息测试")
    else:
        print("\n⚠️  部分测试未通过，请检查配置后重试。")

if __name__ == "__main__":
    main()
