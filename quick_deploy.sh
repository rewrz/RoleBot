#!/bin/bash

# XMPP AI机器人一键部署脚本
# 用于Ubuntu/Debian系统快速部署

set -e

echo "🚀 开始部署XMPP AI机器人..."

# 检查是否为root用户
if [ "$EUID" -eq 0 ]; then
    echo "❌ 请勿使用root用户运行此脚本"
    echo "💡 建议：切换到普通用户后运行"
    exit 1
fi

# 更新系统包
echo "📦 更新系统包..."
sudo apt update && sudo apt upgrade -y

# 安装必要依赖
echo "🔧 安装依赖..."
sudo apt install -y python3 python3-pip python3-venv supervisor git curl

# 创建项目目录
PROJECT_DIR="$HOME/RoleBot"
echo "📁 创建项目目录: $PROJECT_DIR"

if [ -d "$PROJECT_DIR" ]; then
    echo "⚠️  项目目录已存在，备份后重新创建..."
    mv "$PROJECT_DIR" "${PROJECT_DIR}_backup_$(date +%Y%m%d_%H%M%S)"
fi

# 克隆项目（请替换为你的实际仓库地址）
git clone https://github.com/rewrz/RoleBot.git "$PROJECT_DIR"
cd "$PROJECT_DIR"

# 创建虚拟环境并安装依赖
echo "🐍 设置Python环境..."
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 创建默认配置文件
if [ ! -f "config_local.py" ]; then
    cp config.py config_local.py
    echo "📝 已创建配置文件模板：config_local.py"
    echo "⚠️  请编辑配置文件，填入你的XMPP账号和API密钥"
fi

# 创建supervisor配置
echo "⚙️ 创建系统服务..."
sudo tee /etc/supervisor/conf.d/xmpp-bot.conf > /dev/null <<EOF
[program:xmpp-bot]
command=$PROJECT_DIR/venv/bin/python $PROJECT_DIR/xmpp_bot.py
directory=$PROJECT_DIR
user=$USER
autostart=false
autorestart=true
startretries=3
stderr_logfile=/var/log/xmpp-bot.err.log
stdout_logfile=/var/log/xmpp-bot.out.log
environment=PATH="$PROJECT_DIR/venv/bin"
EOF

# 创建日志目录
sudo mkdir -p /var/log/supervisor
sudo chown $USER:$USER /var/log/supervisor

# 重启supervisor
sudo systemctl restart supervisor

echo ""
echo "✅ 部署完成！"
echo ""
echo "🎯 接下来的步骤："
echo "1. 编辑配置文件：nano $PROJECT_DIR/config_local.py"
echo "   - 设置XMPP账号和密码"
echo "   - 添加OpenAI API密钥"
echo ""
echo "2. 启动服务："
echo "   sudo supervisorctl start xmpp-bot"
echo ""
echo "3. 检查状态："
echo "   sudo supervisorctl status xmpp-bot"
echo ""
echo "📖 详细文档："
echo "   - 快速指南：QUICK_DEPLOY.md"
echo "   - 完整文档：DEPLOY_UBUNTU.md"
echo ""
echo "🛠️ 常用命令："
echo "   sudo supervisorctl start/restart/stop xmpp-bot"
echo "   sudo tail -f /var/log/xmpp-bot.out.log"
echo ""
echo "祝使用愉快！🎉"
