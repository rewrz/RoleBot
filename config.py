# -*- coding: utf-8 -*-

import os
import json
import logging

# -- XMPP 配置 --
# 请替换为您的XMPP服务器信息
XMPP_JID = "acg@rewrz.com"  # 您的XMPP账号 (JID)
XMPP_PASSWORD = "yourpassword"  # 您的XMPP账号密码
XMPP_SERVER_HOST = "rewrz.com"  # 您的XMPP服务器地址
XMPP_SERVER_PORT = 5222  # 您的XMPP服务器端口

# -- OpenAI API 配置 --
# API被禁用后，需要等待多少秒才能再次进行健康检查（例如3600秒 = 1小时）
API_COOLDOWN_PERIOD = 3600
# 支持多个API配置，系统会自动切换到可用的API
OPENAI_API_CONFIGS = [
    {
        "name": "gpt-4.1-mini",
        "api_key": "sk-xxxx",
        "base_url": "https://api.rewrz.com/v1",
        "model": "gpt-4.1-mini",
        "weight": 10,
    },
    {
        "name": "openai-gpt-4.1-mini",
        "api_key": "api_key_rewrz.com",
        "base_url": "https://models.github.ai/inference",
        "model": "openai/gpt-4.1-mini",
        "weight": 10,
        "enabled": True
    },
    {
        "name": "Github-gpt-4o-mini",
        "api_key": "api_key_rewrz.com",
        "base_url": "https://models.github.ai/inference",
        "model": "openai/gpt-4o-mini",
        "weight": 10,
        "enabled": True
    },
    {
        "name": "suanleme-Qwen3-32B",
        "api_key": "sk-bdFfzIwBx9lc3Bvu8E4KjpYx59Y4uCSMjWa6LPa6Je8pWQsb",
        "base_url": "https://api.suanli.cn/v1",
        "model": "Qwen3-32B",
        "weight": 10, # 优先级权重，数字越大优先级越高
        "enabled": True
    },
    {
        "name": "Github-gpt-4.1",
        "api_key": "api_key_rewrz.com",
        "base_url": "https://models.github.ai/inference",
        "model": "openai/gpt-4.1",
        "weight": 9,
        "enabled": True
    },
    {
        "name": "Github-gpt-4o",
        "api_key": "api_key_rewrz.com",
        "base_url": "https://models.github.ai/inference",
        "model": "openai/gpt-4o",
        "weight": 9,
        "enabled": True
    },
    {
        "name": "Github-DeepSeek-V3",
        "api_key": "api_key_rewrz.com",
        "base_url": "https://models.github.ai/inference",
        "model": "deepseek/DeepSeek-V3-0324",
        "weight": 9,
        "enabled": True
    },
    {
        "name": "zhipuai-glm-4.5-flash",
        "api_key": "api_key_rewrz.com",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4.5-flash",
        "weight": 8,
        "enabled": True
    },
        {
        "name": "硅基流动-Qwen3-8B",
        "api_key": "api_key_rewrz.com",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "Qwen/Qwen3-8B",
        "weight": 3,
        "enabled": True
    },
    {
        "name": "test-local-LLM",
        "api_key": "local-test-key",
        "base_url": "http://192.168.1.2:1234/v1",
        "model": "qwen3-4b-instruct-2507",
        "weight": 1,
        "enabled": True
    },
    # 可以在这里添加更多API配置
    # {
    #     "name": "backup",
    #     "api_key": "sk-your-backup-key",
    #     "base_url": "https://your-backup-api.com/v1",
    #     "model": "gpt-3.5-turbo",
    #     "weight": 5,
    #     "enabled": True
    # }
]

# -- 图片生成API配置 --
# 硅基流动图片生成API配置
IMAGE_GENERATION_CONFIGS = [
    {
        "name": "siliconflow",
        "api_key": "sk-your-siliconflow-key",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "Kwai-Kolors/Kolors",
        "enabled": True
    },
    # 可以在这里添加更多图片生成API配置
    # {
    #     "name": "backup-image",
    #     "api_key": "sk-your-backup-key",
    #     "base_url": "https://your-backup-api.com/v1",
    #     "model": "Kwai-Kolors/Kolors",
    #     "enabled": True
    # }
]

# 图片生成默认参数
IMAGE_GENERATION_DEFAULTS = {
    "image_size": "1024x1024",
    "batch_size": 1,
    "num_inference_steps": 20,
    "guidance_scale": 7.5
}

# 支持的图片尺寸映射
SUPPORTED_IMAGE_SIZES = {
    "1:1": "1024x1024",
    "3:4": "768x1024",
    "1:2": "720x1440",
    "9:16": "720x1280"
}

# -- 图片上传配置 --
# 临时文件存储目录（改为项目内目录，便于监控和管理）
TEMP_UPLOAD_DIR = "./temp_uploads"

# 支持的图片格式
SUPPORTED_IMAGE_FORMATS = {'.jpg', '.jpeg', '.png', '.webp'}

# 最大上传文件大小 (字节) - 10MB
MAX_UPLOAD_SIZE = 10 * 1024 * 1024

# 上传超时时间 (秒)
UPLOAD_TIMEOUT = 60

# 默认使用的API配置（按优先级自动选择）
# 如果不设置，系统会自动选择权重最高的可用API
DEFAULT_OPENAI_API_NAME = None  # 设为None表示自动选择，设为"name"表示固定使用某个API

# API健康检查配置
API_HEALTH_CHECK_INTERVAL = 300  # API健康检查间隔（秒）
API_FAILURE_THRESHOLD = 2  # API失败次数阈值，超过此值则认为API不可用
API_RECOVERY_THRESHOLD = 1  # API恢复次数阈值，连续成功此次数则认为API恢复正常

# 向后兼容：保留旧的配置方式（如果设置了这些值，会自动转换为新格式）
OPENAI_API_KEY = ""  # 留空表示使用新配置方式
OPENAI_API_BASE_URL = ""  # 留空表示使用新配置方式
OPENAI_MODEL = ""  # 留空表示使用新配置方式

# -- 聊天机器人会话管理配置 --

# 触发记忆总结的对话轮次 (n)
# 当对话达到 n 轮后，机器人会开始总结记忆
SESSION_SUMMARY_TRIGGER_ROUNDS = 8

# 总结后保留的最近对话轮次
# 在进行记忆总结时，会保留最近这几轮的完整对话
ROUNDS_TO_KEEP_AFTER_SUMMARY = 3

# 记忆总结内容的最大字数限制
MAX_SUMMARY_LENGTH = 3000

# -- 主动消息插件配置 (Proactive Messaging) --
#
# 详细配置使用说明:
#
# 1. 任务开关 (enabled):
#    - 全局开关: `PROACTIVE_MESSAGING_CONFIG` 下的 "enabled" 控制整个主动消息功能。
#    - 单任务开关: 每个任务内部的 "enabled" 可以独立控制该任务的启停 (`True` 启用, `False` 禁用)。
#
# 2. 调度类型 (schedule_type):
#    - "interval": (默认) 固定间隔。从机器人启动后，每隔 `interval_seconds` 秒执行一次。
#      示例: `"schedule_type": "interval", "interval_seconds": 600` (每10分钟)
#
#    - "aligned": 对齐间隔。严格按时钟对齐执行，适合“整点”、“半点”等需求。
#      示例: `"schedule_type": "aligned", "interval_seconds": 3600` (每个整点: 1:00, 2:00, ...)
#      示例: `"schedule_type": "aligned", "interval_seconds": 1800` (每个整点和半点: 1:00, 1:30, ...)
#
#    - "daily_at": 每日定时。每天在 `time_of_day` 指定的时间点执行一次 (格式 "HH:MM")。
#      示例: `"schedule_type": "daily_at", "time_of_day": "08:00"` (每天早上8点)
#
#    - "random_interval": 随机间隔。在 0 到 `interval_seconds` 秒之间的随机时间点执行，让触发更自然。
#      示例: `"schedule_type": "random_interval", "interval_seconds": 3600` (每小时内随机触发一次)
#
# 3. 任务动作 (actions):
#    - 一个任务可以包含一个或多个动作，它们会按顺序执行。
#    - 上一个动作的输出结果，可以通过 `{last_result}` 占位符传递给下一个动作。
#
#    支持的动作类型 (type):
#    - "llm_prompt": 调用大语言模型生成文本。
#      - prompt: (str) 发给模型的指令，可包含 `{last_result}`。
#
#    - "tool": 调用项目内置的工具。
#      - tool_name: (str) 工具名称，如 "weather", "almanac"。
#      - params: (dict) 传递给工具的参数，可包含 `{last_result}`。
#
#    - "dify_workflow": 执行在 `DIFY_WORKFLOWS` 中配置的 Dify 工作流。
#      - workflow_name: (str) 在 `DIFY_WORKFLOWS` 中定义的键名。
#      - inputs: (dict, 可选) 覆盖工作流的默认输入参数。
#      - query: (str, 可选) 发送给工作流的查询语句，可包含 `{last_result}`。
#
# 4. 活动时间 (active_hours):
#    - 为任务指定一个活动时间范围，格式为 ["开始时间", "结束时间"]。
#    - 任务只会在这个时间段内执行，其他时间会自动跳过。
#    - 示例: "active_hours": ["07:00", "23:00"] # 任务只在早上7点到晚上11点之间执行。
#
PROACTIVE_MESSAGING_CONFIG = {
    # 是否启用主动消息功能
    "enabled": True,
    # 节日/纪念日祝福和提醒的目标用户JID列表
    # 如果不配置，会自动使用下面第一个任务的 target_jids
    "holiday_target_jids": ["llm@rewrz.com"],
    # 定义一个或多个定时任务
    "tasks": [
        # 任务1：整点问候 (对齐模式)
        # 说明：此任务会在每个整点（如 1:00, 2:00）执行。
        {
            "name": "hourly_greeting",
            "enabled": False,  # 启用此任务
            "type": "generic_task",  # 统一使用 generic_task
            "schedule_type": "aligned",
            "interval_seconds": 3600,
            "active_hours": ["07:00", "23:59"], # 设置活动时间为早上7点到晚上11点59分
            "target_jids": ["llm@rewrz.com"],
            "actions": [
                {
                    "type": "llm_prompt",
                    "prompt": "参考系统提示词中的当前时间以及上下文，给{user_name}（或{user_nickname}）发起一个主动的问候。"
                }
            ]
        },
        # 任务2：每日天气预报 (daily_at 类型)
        # 说明：此任务会在每天早晨 06:30 执行。
        {
            "name": "daily_raw_weather_forecast",
            "enabled": True,
            "type": "generic_task",
            "schedule_type": "daily_at",
            "time_of_day": "06:30",
            "target_jids": ["llm@rewrz.com"],
            "actions": [
                {
                    "type": "tool",
                    "tool_name": "weather",
                    "params": {"city": "北京"}
                }
            ]
        },
        {
            "name": "daily_weather_forecast",
            "enabled": True,  # 启用此任务
            "type": "generic_task",
            "schedule_type": "daily_at",
            "time_of_day": "06:35",
            "target_jids": ["llm@rewrz.com"],
            "actions": [
                {
                    "type": "tool",
                    "tool_name": "weather",
                    "params": {"city": "北京"}
                },
                {
                    "type": "llm_prompt",
                    "prompt": "{last_result}\n\n请按照以下格式回复天气信息，分成两个部分：\n\n===天气预报===\n将天气数据整理为清晰易读的Markdown文本，让数据更易读。\n\n===分析解读===\n向{user_name}（{user_nickname}）分析解读上述天气数据，给出个性化的建议和提醒。\n\n注意：必须包含“===天气预报===”和“===分析解读===”两个部分，用“===”作为分隔符。"
                }
            ]
        },
        # 任务3：每日热点新闻 (daily_at 类型)
        # 说明：此任务会在每天上午 09:00 执行。
        {
            "name": "daily_hot_news",
            "enabled": False,  # 禁用此任务
            "type": "generic_task",
            "schedule_type": "daily_at",
            "time_of_day": "09:00",
            "target_jids": ["llm@rewrz.com"],
            "actions": [
                {
                    "type": "dify_workflow",
                    "workflow_name": "每日热点新闻",
                    "inputs": {"result_num": 3},
                    "query": "获取今天的热点新闻"
                },
                {
                    "type": "llm_prompt",
                    "prompt": "这是今天的热点新闻。用我理性的、挑剔的眼光审视并总结一下吧。\n\n{last_result}"
                }
            ]
        },
        # 新增任务4：午餐提醒 (daily_at 类型)
        # 说明：此任务会在每天中午 12:00 提醒午餐。
        {
            "name": "lunch_reminder",
            "enabled": True, # 启用此任务
            "type": "generic_task",
            "schedule_type": "daily_at",
            "time_of_day": "12:00",
            "target_jids": ["llm@rewrz.com"],
            "actions": [
                {
                    "type": "llm_prompt",
                    "prompt": "参考系统提示词中的当前时间，提醒{user_name}（{user_nickname}）按时吃饭。"
                }
            ]
        },
        # 新增任务5：随机彩蛋 (random_interval 类型)
        # 说明：此任务会在每小时（3600秒）内的任意一个随机时间点触发一次。
        {
            "name": "random_easter_egg",
            "enabled": True,
            "type": "generic_task",
            "schedule_type": "random_interval",
            "interval_seconds": 86400,  # 每天内随机触发一次
            "active_hours": ["07:00", "23:59"],
            "target_jids": ["llm@rewrz.com"],
            "actions": [
                {
                    "type": "llm_prompt",
                    "prompt": "这是一个随机触发的彩蛋任务。参考系统提示词以及上下文，主动、自然地对{user_name}（或{user_nickname}）说点什么。可以是一句突然的关心、一个符合你身份的奇思妙想、或任何你觉得此刻适合说的话。内容要简短、自然，就像是你自己的想法一样。"
                }
            ]
        },
        # 任务6：非对齐模式的问候
        # 说明：此任务会在机器人启动后每隔2.5小时时间执行。
        {
            "name": "2.5hourly_greeting",
            "enabled": True,  # 启用此任务
            "type": "generic_task",  # 统一使用 generic_task
            "schedule_type": "interval",
            "interval_seconds": 9000,
            "active_hours": ["07:00", "23:59"], # 设置活动时间为早上7点到晚上11点59分
            "target_jids": ["llm@rewrz.com"],
            "actions": [
                {
                    "type": "llm_prompt",
                    "prompt": "参考系统提示词中的当前时间以及上下文，给{user_name}（或{user_nickname}）发起一个主动的问候吧。"
                }
            ]
        },
        # 新增任务7：每日黄历播报 (daily_at 类型)
        # 说明：此任务会在每天早上 07:00 执行，播报今日黄历。
        {
            "name": "daily_raw_almanac",
            "enabled": True,
            "type": "generic_task",
            "schedule_type": "daily_at",
            "time_of_day": "07:00",
            "target_jids": ["llm@rewrz.com"],
            "actions": [
                {
                    "type": "tool",
                    "tool_name": "almanac",
                    "params": {}
                }
            ]
        },
        {
            "name": "daily_almanac",
            "enabled": True,
            "type": "generic_task",
            "schedule_type": "daily_at",
            "time_of_day": "07:10",
            "target_jids": ["llm@rewrz.com"],
            "actions": [
                {
                    "type": "tool",
                    "tool_name": "almanac",
                    "params": {}
                },
                {
                    "type": "llm_prompt",
                    "prompt": "{last_result}\n\n请按照以下格式输出黄历信息，分成两个部分：\n\n===今日黄历===\n将黄历数据整理为清晰易读的Markdown格式，让数据更易读。\n\n===分析解读===\n向{user_name}（或{user_nickname}）分析解读上述黄历信息。\n\n注意：必须包含“===今日黄历===”和“===分析解读===”两个部分，用“===”作为分隔符。"
                }
            ]
        },
    ]
}
    
# -- Dify 工作流配置 --
# 支持多个Dify工作流，每个工作流可以有不同的配置
DIFY_WORKFLOWS = {
    "每日热点新闻": {
        "api_url": "http://192.168.1.2/v1/chat-messages",
        "api_key": "api-key-your-dify",
        "default_inputs": {
            "url": "https://hotapi.gal.moe/all",
            "result_num": 5
        },
        "description": "获取每日热点新闻，可通过参数 result_num 指定返回的新闻数量，默认5条，生成结果会同时发送到指定的公众号和邮箱。\n示例：/dify 每日热点 result_num=5 今天有什么新闻"
    },
    "深度研究": {
        "api_url": "http://192.168.1.2/v1/chat-messages",
        "api_key": "api-key-your-dify",
        "default_inputs": {
            "depth": 1
        },
        "description": "获取深度分析，可通过参数 depth 指定分析深度，默认1级，生成结果会发送到指定邮箱。\n示例：/dify 深度研究 depth=1 分析当前经济形势"
    },
    # 可以在这里添加更多工作流配置
    # "新闻摘要": {
    #     "api_url": "http://your-dify-server/v1/chat-messages",
    #     "api_key": "app-your-key",
    #     "default_inputs": {
    #         "source": "news_api",
    #         "max_length": 1000
    #     },
    #     "description": "生成新闻摘要"
    # }
}
# 在这里定义多个角色卡。机器人启动时会加载 `ACTIVE_PERSONA_NAME` 指定的角色。
def _load_personas_from_directory(directory: str = "personas") -> dict:
    """从指定目录加载所有角色卡JSON文件"""
    personas = {}
    # 获取当前脚本所在目录，以构建绝对路径
    base_path = os.path.dirname(os.path.abspath(__file__))
    personas_path = os.path.join(base_path, directory)

    if not os.path.isdir(personas_path):
        logging.warning(f"角色卡目录 '{personas_path}' 不存在，将使用空的角色配置。")
        return {}

    for filename in os.listdir(personas_path):
        if filename.endswith(".json"):
            # 使用文件名（不含.json后缀）作为角色名称
            persona_name = os.path.splitext(filename)[0]
            file_path = os.path.join(personas_path, filename)
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    personas[persona_name] = json.load(f)
                logging.info(f"成功加载角色卡: {persona_name}")
            except json.JSONDecodeError as e:
                logging.error(f"解析角色卡 '{file_path}' 失败: {e}")
            except Exception as e:
                logging.error(f"读取角色卡 '{file_path}' 时发生未知错误: {e}")
    
    if not personas:
        logging.warning("未加载任何角色卡。请检查 'personas' 目录是否为空或文件格式是否正确。")
        
    return personas

# -- 角色卡/Persona 配置 --
# 动态从 'personas' 文件夹加载所有 .json 文件
PERSONAS = _load_personas_from_directory()


# -- 当前激活的角色 --
# 在这里设置你希望机器人使用的角色名称，必须是 PERSONAS 中定义的键之一。
# 机器人启动时会加载此角色。
ACTIVE_PERSONA_NAME = "AIgirl"  # 默认激活的角色名称

# -- 向后兼容旧的 PERSONA_PROMPTS 变量 --
# 方便其他模块平滑过渡
PERSONA_PROMPTS = {name: config["prompt"] for name, config in PERSONAS.items()}
