# 🚀 快速部署指南

## 一键部署脚本

```bash
# 下载并运行一键部署脚本
curl -fsSL https://raw.githubusercontent.com/rewrz/RoleBot/main/quick_deploy.sh | bash
```

## 手动快速部署（5分钟完成）

### 步骤1：安装依赖
```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv supervisor git
```

### 步骤2：克隆项目
```bash
git clone https://github.com/rewrz/RoleBot.git
cd RoleBot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 步骤3：快速配置
```bash
# 复制配置模板
cp config.py config_local.py

# 编辑关键配置（只需修改这几个）
nano config_local.py
# 修改：
# XMPP_JID = "your-xmpp-account@domain.com"
# XMPP_PASSWORD = "your-password"
# OPENAI_API_CONFIGS = [...]  # 添加你的API密钥
```

### 步骤4：创建服务
```bash
# 创建supervisor配置
sudo tee /etc/supervisor/conf.d/xmpp-bot.conf > /dev/null <<EOF
[program:xmpp-bot]
command=$(pwd)/venv/bin/python $(pwd)/xmpp_bot.py
directory=$(pwd)
autostart=true
autorestart=true
stderr_logfile=/var/log/xmpp-bot.err.log
stdout_logfile=/var/log/xmpp-bot.out.log
EOF

# 启动服务
sudo supervisorctl reread && sudo supervisorctl update && sudo supervisorctl start xmpp-bot
```

### 步骤5：检查状态
```bash
sudo supervisorctl status xmpp-bot
sudo tail -f /var/log/xmpp-bot.out.log
```

## 常用命令

```bash
# 启动/重启/停止
sudo supervisorctl start/restart/stop xmpp-bot

# 查看日志
sudo tail -f /var/log/xmpp-bot.out.log

# 检查状态
sudo supervisorctl status xmpp-bot
```

## 故障快速排除

**服务没启动？**
```bash
sudo supervisorctl tail xmpp-bot  # 查看错误日志
```

**XMPP连接失败？**
```bash
# 检查网络
ping your-xmpp-server.com
# 检查端口
telnet your-xmpp-server.com 5222
```

**API错误？**
```bash
# 测试API连接
curl -H "Authorization: Bearer your-api-key" https://api.siliconflow.cn/v1/models
```

## 完成！🎉

现在你的XMPP AI机器人已经在后台24小时运行了！

### 私聊使用方式：
- 发送消息给机器人账号开始聊天
- 使用 `/help` 查看可用指令
- 使用 `/status` 查看机器人状态
- 使用 `/reset` 重置对话记忆

### 群聊使用方式：
- 邀请机器人加入群聊
- 在群聊中@机器人昵称开始对话：`@机器人昵称 你好`
- 使用指令：`@机器人昵称 /t2img 一只可爱的小猫`
- 支持所有功能：AI对话、图片生成、Dify工作流等

## 高级配置（可选）

如需高级功能，请参考 `DEPLOY_UBUNTU.md` 完整文档。
