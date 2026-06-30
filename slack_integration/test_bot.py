"""
测试Slack AI助理的脚本

这个脚本可以在不实际发送到Slack的情况下测试AI响应功能
"""

import os
import sys
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 添加父目录到路径以导入app模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import generate_ai_response, AI_MODEL_PROVIDER


def test_ai_response():
    """测试AI响应"""
    print(f"🤖 使用AI提供商: {AI_MODEL_PROVIDER}")
    print("=" * 60)
    
    test_messages = [
        "你好！",
        "请介绍一下你自己",
        "今天天气怎么样？",
        "能帮我解释一下什么是机器学习吗？",
    ]
    
    test_channel = "test_channel_001"
    
    for i, message in enumerate(test_messages, 1):
        print(f"\n📨 测试消息 {i}: {message}")
        print("-" * 60)
        
        try:
            response = generate_ai_response(message, test_channel)
            print(f"✅ AI回复:\n{response}")
        except Exception as e:
            print(f"❌ 错误: {str(e)}")
        
        print("-" * 60)
    
    print("\n" + "=" * 60)
    print("✨ 测试完成！")


def test_environment():
    """测试环境配置"""
    print("🔍 检查环境配置...")
    print("=" * 60)
    
    required_vars = {
        "SLACK_BOT_TOKEN": os.getenv("SLACK_BOT_TOKEN"),
        "AI_MODEL_PROVIDER": os.getenv("AI_MODEL_PROVIDER"),
    }
    
    # 根据提供商检查对应的API密钥
    if os.getenv("AI_MODEL_PROVIDER") == "anthropic":
        required_vars["ANTHROPIC_API_KEY"] = os.getenv("ANTHROPIC_API_KEY")
    else:
        required_vars["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY")
    
    all_ok = True
    for var_name, var_value in required_vars.items():
        if var_value:
            # 不显示完整的密钥，只显示前后几位
            if "KEY" in var_name or "TOKEN" in var_name:
                display_value = var_value[:10] + "..." + var_value[-4:]
            else:
                display_value = var_value
            print(f"✅ {var_name}: {display_value}")
        else:
            print(f"❌ {var_name}: 未设置")
            all_ok = False
    
    print("=" * 60)
    
    if all_ok:
        print("✨ 所有必需的环境变量都已设置！")
        return True
    else:
        print("⚠️  有环境变量未设置，请检查.env文件")
        return False


if __name__ == "__main__":
    print("🚀 Slack AI助理测试工具")
    print()
    
    # 首先测试环境
    if test_environment():
        print("\n" + "=" * 60)
        input("按Enter键开始测试AI响应...")
        test_ai_response()
    else:
        print("\n请先配置环境变量再运行测试。")
        sys.exit(1)
