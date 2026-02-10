# Ubuntu系统部署指南

本文档详细说明如何在Ubuntu系统上部署XMPP AI机器人作为常驻后台服务，实现24小时运行。

## 系统要求

- Ubuntu 18.04 或更高版本
- Python 3.8 或更高版本
- 至少1GB RAM
- 至少2GB 磁盘空间
- 稳定的网络连接

## 部署步骤

### 步骤1：系统准备

```bash
# 更新系统包
sudo apt update && sudo apt upgrade -y

# 安装必要的系统依赖
sudo apt install -y python3 python3-pip python3-venv git curl wget

# 安装编译工具（用于编译某些Python扩展）
sudo apt install -y build-essential python3-dev

# 安装supervisor（用于管理后台服务）
sudo apt install -y supervisor

# 创建机器人专用用户（可选但推荐）
sudo useradd -m -s /bin/bash xmppbot
sudo usermod -aG sudo xmppbot
```

### 步骤2：克隆项目并安装依赖

```bash
# 切换到机器人用户（如果创建了）
sudo su - xmppbot

# 克隆项目（替换为你的仓库地址）
git clone https://github.com/rewrz/RoleBot.git
cd RoleBot

# 创建Python虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装Python依赖
pip install -r requirements.txt

# 退出机器人用户
exit
```

### 步骤3：配置机器人

```bash
# 编辑配置文件
nano config.py

# 确保以下配置正确：
# - XMPP_JID: 你的XMPP账号
# - XMPP_PASSWORD: 你的XMPP密码
# - XMPP_SERVER_HOST: XMPP服务器地址
# - OPENAI_API_CONFIGS: OpenAI API配置
```

### 步骤4：创建系统服务

```bash
# 创建supervisor配置文件
sudo nano /etc/supervisor/conf.d/xmpp-bot.conf
```

在文件中添加以下内容：

```ini
[program:xmpp-bot]
command=/home/xmppbot/RoleBot/venv/bin/python /home/xmppbot/RoleBot/xmpp_bot.py
directory=/home/xmppbot/RoleBot
user=xmppbot
autostart=true
autorestart=true
startretries=3
stderr_logfile=/var/log/xmpp-bot.err.log
stdout_logfile=/var/log/xmpp-bot.out.log
environment=PATH="/home/xmppbot/RoleBot/venv/bin"
```

### 步骤5：配置日志轮转

```bash
# 创建日志目录
sudo mkdir -p /var/log/supervisor
sudo chown xmppbot:xmppbot /var/log/supervisor

# 创建logrotate配置
sudo nano /etc/logrotate.d/xmpp-bot
```

在文件中添加以下内容：

```bash
/var/log/xmpp-bot*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 xmppbot xmppbot
}
```

### 步骤6：启动服务

```bash
# 重新加载supervisor配置
sudo supervisorctl reread
sudo supervisorctl update

# 启动机器人服务
sudo supervisorctl start xmpp-bot

# 检查服务状态
sudo supervisorctl status xmpp-bot

# 查看实时日志
sudo tail -f /var/log/xmpp-bot.out.log
```

### 步骤7：设置开机自启

```bash
# 启用supervisor开机自启
sudo systemctl enable supervisor
sudo systemctl start supervisor

# 检查supervisor状态
sudo systemctl status supervisor
```

## 管理命令

### 服务管理

```bash
# 启动服务
sudo supervisorctl start xmpp-bot

# 停止服务
sudo supervisorctl stop xmpp-bot

# 重启服务
sudo supervisorctl restart xmpp-bot

# 查看状态
sudo supervisorctl status xmpp-bot

# 查看日志
sudo supervisorctl tail -f xmpp-bot
```

### 日志管理

```bash
# 查看错误日志
sudo tail -f /var/log/xmpp-bot.err.log

# 查看输出日志
sudo tail -f /var/log/xmpp-bot.out.log

# 手动轮转日志
sudo logrotate -f /etc/logrotate.d/xmpp-bot
```

## 故障排除

### 常见问题及解决方案

#### 1. 服务启动失败

```bash
# 检查日志
sudo supervisorctl tail xmpp-bot

# 检查Python环境
/home/xmppbot/RoleBot/venv/bin/python -c "import xmpp_bot; print('Import successful')"

# 检查配置文件语法
/home/xmppbot/RoleBot/venv/bin/python -m py_compile config.py
```

#### 2. XMPP连接失败

- 检查XMPP服务器地址和端口
- 确认账号凭据正确
- 检查防火墙设置
- 确认网络连接正常

#### 3. OpenAI API错误

- 检查API密钥是否有效
- 确认网络能访问OpenAI API
- 检查API配额是否充足

#### 4. 内存不足

```bash
# 检查内存使用
free -h

# 如果内存不足，考虑优化配置
nano config.py
# 调整以下参数：
# - MAX_SUMMARY_LENGTH: 减小值
# - max_sessions: 减小值
# - user_activity_expiry: 减小值
```

## 监控和维护

### 系统监控

```bash
# 检查系统资源
htop

# 检查磁盘空间
df -h

# 检查网络连接
ping -c 3 your-xmpp-server.com

# 检查服务端口（通常是5222 for XMPP）
netstat -tuln | grep 5222
```

### 定期维护

```bash
# 每周清理旧日志
sudo find /var/log -name "xmpp-bot*.log.*" -mtime +7 -delete

# 每月重启服务（可选）
sudo supervisorctl restart xmpp-bot

# 检查和更新依赖（每月）
cd /home/xmppbot/RoleBot
source venv/bin/activate
pip list --outdated
pip install -r requirements.txt
```

### 备份策略

```bash
# 创建备份脚本
nano /home/xmppbot/backup.sh
```

备份脚本内容：

```bash
#!/bin/bash
BACKUP_DIR="/home/xmppbot/backup"
DATE=$(date +%Y%m%d_%H%M%S)

# 创建备份目录
mkdir -p $BACKUP_DIR

# 备份项目文件
tar -czf $BACKUP_DIR/xmpp_bot_backup_$DATE.tar.gz /home/xmppbot/RoleBot

# 保留最近7天的备份
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete

echo "Backup completed: $BACKUP_DIR/xmpp_bot_backup_$DATE.tar.gz"
```

```bash
# 设置脚本权限
chmod +x /home/xmppbot/backup.sh

# 添加到crontab（每天凌晨2点备份）
crontab -e
# 添加以下行：
# 0 2 * * * /home/xmppbot/backup.sh
```

## 安全建议

1. **防火墙配置**：
```bash
# 只允许必要的端口
sudo ufw allow 5222/tcp  # XMPP客户端端口
sudo ufw allow 5269/tcp  # XMPP服务器端口（如果需要）
sudo ufw allow 80/tcp    # 如果需要Web管理
sudo ufw allow 443/tcp   # 如果需要HTTPS
```

2. **定期更新**：
```bash
# 每月系统更新
sudo apt update && sudo apt upgrade -y

# 每月Python依赖更新
cd /home/xmppbot/RoleBot
source venv/bin/activate
pip install -r requirements.txt --upgrade
```

3. **监控和警报**：
```bash
# 安装监控工具
sudo apt install -y htop iotop nethogs

# 设置关键日志监控
sudo apt install -y logwatch
sudo nano /etc/logwatch/conf/logwatch.conf
# 配置邮件通知
```

## 性能优化

### 对于高负载情况

1. **增加系统资源**：
   - 增加RAM（推荐4GB+）
   - 使用SSD硬盘
   - 增加CPU核心数

2. **优化配置**：
```python
# config.py中调整以下参数
SESSION_SUMMARY_TRIGGER_ROUNDS = 10  # 增加触发总结的轮次
ROUNDS_TO_KEEP_AFTER_SUMMARY = 2     # 减少保留轮次
MAX_SUMMARY_LENGTH = 2000           # 减少总结长度
API_HEALTH_CHECK_INTERVAL = 600     # 增加健康检查间隔
```

3. **使用生产级数据库**（可选）：
   - 考虑使用Redis存储会话数据
   - 使用PostgreSQL存储长期数据

## 附录：快速部署脚本

创建一个一键部署脚本：

```bash
nano deploy.sh
```

脚本内容：

```bash
#!/bin/bash

# 一键部署脚本
set -e

echo "开始部署XMPP机器人..."

# 系统更新
sudo apt update && sudo apt upgrade -y

# 安装依赖
sudo apt install -y python3 python3-pip python3-venv git curl wget supervisor

# 创建用户
sudo useradd -m -s /bin/bash xmppbot || true

# 克隆项目（替换为你的仓库地址）
git clone https://github.com/rewrz/RoleBot.git /home/xmppbot/
cd /home/xmppbot/RoleBot

# 设置权限
sudo chown -R xmppbot:xmppbot /home/xmppbot/RoleBot

# 创建虚拟环境并安装依赖
sudo -u xmppbot python3 -m venv venv
sudo -u xmppbot ./venv/bin/pip install -r requirements.txt

# 创建supervisor配置
sudo tee /etc/supervisor/conf.d/xmpp-bot.conf > /dev/null <<EOF
[program:xmpp-bot]
command=/home/xmppbot/RoleBot/venv/bin/python /home/xmppbot/RoleBot/xmpp_bot.py
directory=/home/xmppbot/RoleBot
user=xmppbot
autostart=true
autorestart=true
startretries=3
stderr_logfile=/var/log/xmpp-bot.err.log
stdout_logfile=/var/log/xmpp-bot.out.log
environment=PATH="/home/xmppbot/RoleBot/venv/bin"
EOF

# 创建日志目录
sudo mkdir -p /var/log/supervisor
sudo chown xmppbot:xmppbot /var/log/supervisor

# 重启supervisor
sudo systemctl restart supervisor

echo "部署完成！"
echo "请编辑配置文件：nano /home/xmppbot/RoleBot/config.py"
echo "然后启动服务：sudo supervisorctl start xmpp-bot"
```

设置脚本权限并运行：

```bash
chmod +x deploy.sh
./deploy.sh
```

## 支持

如果遇到问题，请：

1. 检查日志文件：`/var/log/xmpp-bot.out.log` 和 `/var/log/xmpp-bot.err.log`
2. 确认配置文件正确
3. 检查网络连接和API密钥
4. 查看supervisor状态：`sudo supervisorctl status`

## 使用指南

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

### 主动消息功能 (Proactive Messaging)

机器人现在具备了主动向用户发送消息的能力，可以用于定时问候、天气预报、新闻推送等场景。

#### 配置方法

所有主动消息任务都在 `config.py` 文件中的 `PROACTIVE_MESSAGING_CONFIG` 部分进行配置。

1.  **启用功能**:
    确保 `"enabled": True`。

2.  **配置任务列表**:
    `"tasks"` 是一个列表，您可以定义一个或多个定时任务。每个任务都是一个字典，包含以下关键字段：
    - `"name"`: 任务的名称，方便识别。
    - `"type"`: 任务的类型。目前支持：
        - `"llm_prompt"`: 直接调用大模型生成内容。
        - `"weather_forecast"`: 获取天气预报并让大模型进行包装。
    - `"interval_seconds"`: 任务执行的频率，单位为秒。例如 `3600` 代表每小时执行一次。
    - `"target_jids"`: 一个JID列表，所有在列表中的用户都会收到此任务推送的消息。**请务必将示例JID修改为您自己的XMPP账号**。
    - `"prompt"`: 指导大模型生成内容的提示词。
        - 对于 `llm_prompt` 类型，这是一个直接的指令。
        - 对于 `weather_forecast` 类型，这是一个模板，其中 `{city}` 和 `{weather_data}` 会被自动替换。
    - `"cities"`: (仅用于 `weather_forecast` 类型) 一个城市名称列表，机器人会为列表中的每个城市获取天气并发送。

### 临时提醒功能 (/remind) 

机器人可以根据您的指令，在指定时间后提醒您某件事情。这是一个非常方便的临时待办事项功能。 

#### 使用方法
- 发送指令 `/remind <时间描述> <提醒内容>` 即可设置一个一次性的提醒。 
  - 时间描述：支持自然语言，如 15分钟后, 1小时后, 明天上午10点。
  - 提醒内容：您希望机器人提醒您的具体事项。
- 示例：
  - `/remind 15分钟后 提醒我去开会`
  - `/remind 1小时后 去楼下拿快递`
  - `/remind 明天上午10点 记得提交周报`

#### 配置示例

```python
# config.py

PROACTIVE_MESSAGING_CONFIG = {
    "enabled": True,
    "tasks": [
        {
            "name": "daily_weather_forecast",
            "type": "weather_forecast",
            "interval_seconds": 86400, # 每天一次
            "target_jids": [
                "your_jid@your_server.com", # <-- 修改这里
            ],
            "cities": ["南京", "北京"],
            "prompt": "这是今天 {city} 的天气预报，请你以一个朋友的口吻，结合下面的天气数据，生成一段自然、温暖的提醒。\n\n# 天气数据\n{weather_data}"
        }
    ]
}
```

祝部署成功！🎉
