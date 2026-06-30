#!/bin/bash

# Slack AI助理快速部署脚本
# 适用于Ubuntu/Debian服务器

set -e  # 遇到错误立即退出

echo "🚀 Slack AI助理部署脚本"
echo "======================================"
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 检查是否为root用户
if [ "$EUID" -ne 0 ]; then 
    echo -e "${RED}错误: 请使用root用户运行此脚本${NC}"
    echo "使用: sudo bash deploy.sh"
    exit 1
fi

echo "✅ 权限检查通过"
echo ""

# 1. 更新系统
echo "📦 更新系统包..."
apt update && apt upgrade -y

# 2. 安装必要软件
echo "📦 安装必要软件..."
apt install -y python3 python3-pip python3-venv nginx git curl

# 3. 安装certbot
echo "📦 安装SSL证书工具..."
apt install -y certbot python3-certbot-nginx

echo ""
echo "✅ 系统环境准备完成"
echo ""

# 4. 询问部署路径
echo "📂 配置部署路径"
read -p "请输入部署路径 (默认: /opt/slack-ai-assistant): " DEPLOY_PATH
DEPLOY_PATH=${DEPLOY_PATH:-/opt/slack-ai-assistant}

# 创建目录
mkdir -p "$DEPLOY_PATH"
cd "$DEPLOY_PATH"

echo "将部署到: $DEPLOY_PATH"
echo ""

# 5. 询问是否从Git克隆
echo "📥 获取代码"
read -p "是否从Git仓库克隆代码？(y/n, 默认n): " CLONE_GIT
CLONE_GIT=${CLONE_GIT:-n}

if [ "$CLONE_GIT" = "y" ] || [ "$CLONE_GIT" = "Y" ]; then
    read -p "请输入Git仓库URL: " GIT_URL
    git clone "$GIT_URL" .
    
    # 如果代码在子目录中
    if [ -d "slack_integration" ]; then
        cd slack_integration
    fi
else
    echo "请手动上传代码到 $DEPLOY_PATH"
    echo "上传完成后，按Enter继续..."
    read
fi

echo ""

# 6. 创建虚拟环境
echo "🐍 创建Python虚拟环境..."
python3 -m venv venv
source venv/bin/activate

# 7. 安装依赖
echo "📦 安装Python依赖..."
pip install -r requirements.txt

echo ""

# 8. 配置环境变量
echo "⚙️  配置环境变量"
echo ""

if [ ! -f .env ]; then
    echo "创建 .env 文件..."
    
    read -p "Slack Bot Token (xoxb-...): " SLACK_BOT_TOKEN
    read -p "Slack Signing Secret: " SLACK_SIGNING_SECRET
    read -p "AI Provider (openai/anthropic): " AI_PROVIDER
    
    if [ "$AI_PROVIDER" = "openai" ]; then
        read -p "OpenAI API Key: " AI_API_KEY
        echo "OPENAI_API_KEY=$AI_API_KEY" >> .env
    else
        read -p "Anthropic API Key: " AI_API_KEY
        echo "ANTHROPIC_API_KEY=$AI_API_KEY" >> .env
    fi
    
    cat > .env << EOF
SLACK_BOT_TOKEN=$SLACK_BOT_TOKEN
SLACK_SIGNING_SECRET=$SLACK_SIGNING_SECRET
AI_MODEL_PROVIDER=$AI_PROVIDER
EOF
    
    if [ "$AI_PROVIDER" = "openai" ]; then
        echo "OPENAI_API_KEY=$AI_API_KEY" >> .env
    else
        echo "ANTHROPIC_API_KEY=$AI_API_KEY" >> .env
    fi
    
    echo "✅ .env 文件已创建"
else
    echo "⚠️  .env 文件已存在，跳过创建"
fi

echo ""

# 9. 创建systemd服务
echo "🔧 配置systemd服务..."

cat > /etc/systemd/system/slack-ai-assistant.service << EOF
[Unit]
Description=Slack AI Assistant
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$DEPLOY_PATH
Environment="PATH=$DEPLOY_PATH/venv/bin"
ExecStart=$DEPLOY_PATH/venv/bin/gunicorn -w 4 -b 0.0.0.0:3000 --timeout 120 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable slack-ai-assistant
systemctl start slack-ai-assistant

echo "✅ systemd服务已配置并启动"
echo ""

# 10. 配置Nginx
echo "🌐 配置Nginx反向代理"
read -p "请输入您的域名 (如: bot.yourdomain.com): " DOMAIN

cat > /etc/nginx/sites-available/slack-ai-assistant << EOF
server {
    listen 80;
    server_name $DOMAIN;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF

ln -sf /etc/nginx/sites-available/slack-ai-assistant /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx

echo "✅ Nginx配置完成"
echo ""

# 11. 配置SSL
echo "🔒 配置SSL证书"
read -p "是否现在配置SSL证书？(y/n, 推荐y): " SETUP_SSL
SETUP_SSL=${SETUP_SSL:-y}

if [ "$SETUP_SSL" = "y" ] || [ "$SETUP_SSL" = "Y" ]; then
    echo "请确保域名 $DOMAIN 已经解析到此服务器的IP"
    read -p "域名已解析？按Enter继续..." 
    
    certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --email admin@"$DOMAIN" || {
        echo -e "${YELLOW}⚠️  SSL配置失败，您可以稍后手动运行:${NC}"
        echo "certbot --nginx -d $DOMAIN"
    }
else
    echo "跳过SSL配置"
    echo "稍后可以运行: certbot --nginx -d $DOMAIN"
fi

echo ""

# 12. 配置防火墙
echo "🔥 配置防火墙"
ufw allow 22
ufw allow 80
ufw allow 443
ufw --force enable

echo "✅ 防火墙配置完成"
echo ""

# 13. 检查服务状态
echo "🔍 检查服务状态..."
systemctl status slack-ai-assistant --no-pager || true

echo ""
echo "======================================"
echo "✨ 部署完成！"
echo "======================================"
echo ""
echo "📝 重要信息："
echo "1. 服务地址: https://$DOMAIN"
echo "2. 健康检查: https://$DOMAIN/health"
echo "3. Slack事件URL: https://$DOMAIN/slack/events"
echo ""
echo "🔧 有用的命令："
echo "  查看日志: journalctl -u slack-ai-assistant -f"
echo "  重启服务: systemctl restart slack-ai-assistant"
echo "  查看状态: systemctl status slack-ai-assistant"
echo ""
echo "📚 下一步："
echo "1. 访问 https://$DOMAIN/health 确认服务运行正常"
echo "2. 在Slack配置Event Subscriptions URL: https://$DOMAIN/slack/events"
echo "3. 在Slack中测试机器人"
echo ""
echo "如有问题，请查看日志: journalctl -u slack-ai-assistant -n 100"
echo ""
