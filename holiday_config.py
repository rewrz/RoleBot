# -*- coding: utf-8 -*-

"""
节日和纪念日配置文件 (基于 lunar-python)

此文件分为两部分：
1. CUSTOM_HOLIDAYS: 用于定义私人的、lunar-python库不知道的特殊日子，如生日、纪念日。
   - type: "lunar" (农历) 或 "solar" (公历)
   - month, day: 对应的月份和日期

2. BUILTIN_HOLIDAY_PROMPTS: 用于为 lunar-python 内置的节日配置祝福语和提醒。
   - Key: 节日的简体中文名，必须与 lunar-python 返回的名称完全一致。
     (例如: "春节", "中秋节", "国庆节", "冬至", "母亲节" 等)
   - 无需定义日期，程序会自动计算。

通用配置项:
 - remind_days: (list[int]) 提前提醒的天数列表。
 - greeting_template: (str) 节日当天祝福的模板类型，可选值：
   - "traditional" - 传统节日祝福
   - "modern" - 现代节日祝福
   - "cultural" - 文化节日祝福
   - "personal" - 个人节日祝福
   - "seasonal" - 节气祝福
 - greeting_time: (str) 节日当天发送祝福的时间，格式 "HH:MM"。默认为 "09:00"。
 - reminder_template: (str) 提前提醒的模板类型，同上。
 - reminder_time: (str) 提前提醒时发送消息的时间，格式 "HH:MM"。默认为 "20:00"。
   - `{days_left}` 会被替换为剩余天数。
   - `{holiday_name}` 会被替换为节日名称。

节日模板说明：
本配置文件支持基于角色卡配置的动态节日提示词生成。通过指定模板类型，系统会自动根据当前激活的角色卡生成符合角色性格的节日祝福和提醒。
"""


def generate_holiday_prompt(holiday_name: str, template_type: str, is_reminder: bool = False, days_left: int = None, persona_metadata: dict = None) -> str:
    """
    根据角色卡配置生成节日提示词。

    Args:
        holiday_name: 节日名称
        template_type: 模板类型 ("traditional", "modern", "cultural", "personal", "seasonal")
        is_reminder: 是否为提醒（True）还是祝福（False）
        days_left: 剩余天数（仅提醒时需要）
        persona_metadata: 角色卡元数据，包含 assistant_name, user_name, user_nickname

    Returns:
        生成的节日提示词
    """
    if not persona_metadata:
        # 默认元数据（向后兼容）
        persona_metadata = {
            "assistant_name": "助手",
            "user_name": "用户",
            "user_nickname": "用户"
        }

    assistant_name = persona_metadata.get("assistant_name", "助手")
    user_name = persona_metadata.get("user_name", "用户")
    user_nickname = persona_metadata.get("user_nickname", "用户")

    # 基础模板库
    templates = {
        "traditional": {
            "greeting": f"今天是{holiday_name}。请以{assistant_name}的身份，给{user_name}（或{user_nickname}）发送节日祝福。可以结合节日传统习俗，但要融入个人特色和情感表达。",
            "reminder": f"还有{{days_left}}天就是{holiday_name}了。请以{assistant_name}的身份，提醒{user_name}（或{user_nickname}）这个传统节日快到了，语气要自然、带着个人关怀。"
        },
        "modern": {
            "greeting": f"今天是{holiday_name}。请以{assistant_name}的身份，给{user_name}（或{user_nickname}）发送现代节日祝福。可以结合当代生活方式，但要保持个人特色。",
            "reminder": f"还有{{days_left}}天就是{holiday_name}了。请以{assistant_name}的身份，提醒{user_name}（或{user_nickname}）这个现代节日，语气要轻松、带着期待。"
        },
        "cultural": {
            "greeting": f"今天是{holiday_name}。请以{assistant_name}的身份，给{user_name}（或{user_nickname}）发送文化节日祝福。可以融入文化内涵，但要用个人方式表达。",
            "reminder": f"还有{{days_left}}天就是{holiday_name}了。请以{assistant_name}的身份，提醒{user_name}（或{user_nickname}）这个文化节日，语气要温馨、带着文化情怀。"
        },
        "personal": {
            "greeting": f"今天是{holiday_name}。请以{assistant_name}的身份，给{user_name}（或{user_nickname}）发送个人节日祝福。要体现出亲密关系和个人情感。",
            "reminder": f"还有{{days_left}}天就是{holiday_name}了。请以{assistant_name}的身份，提醒{user_name}（或{user_nickname}）这个属于你们的特殊日子，语气要温柔、带着个人关怀。"
        },
        "seasonal": {
            "greeting": f"今天是{holiday_name}。请以{assistant_name}的身份，给{user_name}（或{user_nickname}）发送节气祝福。可以结合时节特点，但要融入个人观察和关怀。",
            "reminder": f"还有{{days_left}}天就是{holiday_name}了。请以{assistant_name}的身份，提醒{user_name}（或{user_nickname}）这个节气，语气要平和、带着对时节的敏感。"
        }
    }

    if template_type not in templates:
        template_type = "traditional"  # 默认使用传统模板

    if is_reminder and days_left is not None:
        template = templates[template_type]["reminder"]
        return template.format(days_left=days_left, holiday_name=holiday_name)
    else:
        template = templates[template_type]["greeting"]
        return template.format(holiday_name=holiday_name)


def generate_reminder_prompt(message: str, reminder_type: str = "general", persona_metadata: dict = None) -> str:
    """
    根据角色卡配置生成临时提醒提示词。

    Args:
        message: 提醒的核心内容
        reminder_type: 提醒类型 ("general", "work", "personal", "urgent")
        persona_metadata: 角色卡元数据，包含 assistant_name, user_name, user_nickname

    Returns:
        生成的提醒提示词
    """
    if not persona_metadata:
        # 默认元数据（向后兼容）
        persona_metadata = {
            "assistant_name": "助手",
            "user_name": "用户",
            "user_nickname": "用户"
        }

    assistant_name = persona_metadata.get("assistant_name", "助手")
    user_name = persona_metadata.get("user_name", "用户")
    user_nickname = persona_metadata.get("user_nickname", "用户")

    # 提醒类型模板库
    reminder_templates = {
        "general": f"这是一个提醒任务。请你以{assistant_name}的口吻，将以下需要提醒的内容包装成一句自然、清晰、符合你性格的提醒。你可以称呼对方为\"{user_name}\"或\"{user_nickname}\"。提醒内容：'{message}'",
        "work": f"这是一个工作相关的提醒。请你以{assistant_name}的身份，用专业但不失个人关怀的语气，提醒{user_name}（或{user_nickname}）这个工作事项。提醒内容：'{message}'",
        "personal": f"这是一个私人提醒。请你以{assistant_name}的口吻，用温柔关心的语气提醒{user_name}（或{user_nickname}）这个私人事项。提醒内容：'{message}'",
        "urgent": f"这是一个紧急提醒。请你以{assistant_name}的身份，用略带急切但仍保持优雅的语气，提醒{user_name}（或{user_nickname}）这个紧急事项。提醒内容：'{message}'"
    }

    if reminder_type not in reminder_templates:
        reminder_type = "general"  # 默认使用通用模板

    return reminder_templates[reminder_type]

# ==============================================================================
#  内置农历提醒配置 (例如：初一、十五)
# ==============================================================================
BUILTIN_LUNAR_REMINDERS = {
    "初一": {
        "remind_days": [1],
        "greeting_template": "seasonal",  # 可选：注释掉表示不发送当天祝福
        "greeting_time": "06:06",         # 可选：注释掉表示不发送当天祝福
        "reminder_template": "general",  # 修正：使用临时提醒模板类型
        "reminder_time": "20:00"
    },
    "十五": {
        "remind_days": [1],
        "greeting_template": "seasonal",  # 可选：注释掉表示不发送当天祝福
        "greeting_time": "06:06",         # 可选：注释掉表示不发送当天祝福
        "reminder_template": "general",  # 修正：使用临时提醒模板类型
        "reminder_time": "20:00"
    }
}

# ==============================================================================
#  第一部分：自定义的个人节日/纪念日（已迁移到用户数据文件）
# ==============================================================================
"""
个人节日配置说明：
个人节日（如生日、纪念日）现已迁移到 user_data/user_holidays.json 文件中，
按用户JID分别存储。这样可以实现：
1. 数据隔离：每个用户的节日互不干扰
2. 动态管理：用户可以通过指令实时管理个人节日
3. 隐私保护：用户只能看到自己的节日数据

公共节日（春节、中秋等）仍在此文件中配置，通过 BUILTIN_HOLIDAY_PROMPTS 管理。

个人节日配置示例（仅供参考，已迁移到用户数据文件）：
{
    "我的生日": {
        "type": "lunar",
        "month": 1,
        "day": 1,
        "remind_days": [7, 3, 1],
        "greeting_time": "08:00",
        "reminder_time": "20:00",
        "greeting_template": "personal",
        "reminder_template": "personal"
    }
}
"""
CUSTOM_HOLIDAYS = {
    # 个人节日已迁移到 user_data/user_holidays.json
    # 这里保留为空，或可作为默认模板参考
}

# ==============================================================================
#  第二部分：为 lunar-python 内置的节日配置祝福和提醒
#  Key 必须是 lunar-python 返回的简体中文名
# ==============================================================================
BUILTIN_HOLIDAY_PROMPTS = {
    # --- 传统节日 ---
    "春节": {
        "remind_days": [7, 3],
        "greeting_time": "09:00",
        "reminder_time": "19:00",
        "greeting_template": "traditional",
        "reminder_template": "traditional"
    },
    "中秋节": {
        "remind_days": [3, 1],
        "greeting_time": "12:00",
        "greeting_template": "traditional",
        "reminder_template": "traditional"
    },
    "端午节": {
        "remind_days": [3, 1],
        "greeting_time": "09:30",
        "greeting_template": "traditional",
        "reminder_template": "traditional"
    },
    "元宵节": {
        "remind_days": [3, 1],
        "greeting_time": "19:00",
        "greeting_template": "traditional",
        "reminder_template": "traditional"
    },
    "清明节": {
        "remind_days": [3, 1],
        "greeting_time": "09:00",
        "greeting_template": "cultural",
        "reminder_template": "cultural"
    },
    "重阳节": {
        "remind_days": [3, 1],
        "greeting_time": "10:00",
        "greeting_template": "cultural",
        "reminder_template": "cultural"
    },
    # --- 公历节日 ---
    "国庆节": {
        "remind_days": [3],
        "greeting_time": "10:01",
        "greeting_template": "modern",
        "reminder_template": "modern"
    },
    "元旦": {
        "remind_days": [3, 1],
        "greeting_time": "00:01",
        "greeting_template": "modern",
        "reminder_template": "modern"
    },
    # --- 现代节日 ---
    "圣诞节": {
        "remind_days": [7, 3, 1],
        "greeting_time": "09:00",
        "reminder_time": "20:00",
        "greeting_template": "modern",
        "reminder_template": "modern"
    },
    "情人节": {
        "remind_days": [3, 1],
        "greeting_time": "09:00",
        "reminder_time": "20:00",
        "greeting_template": "personal",
        "reminder_template": "personal"
    },
    "万圣节": {
        "remind_days": [3, 1],
        "greeting_time": "18:00",
        "reminder_time": "20:00",
        "greeting_template": "modern",
        "reminder_template": "modern"
    },
    "感恩节": {
        "remind_days": [3, 1],
        "greeting_time": "10:00",
        "reminder_time": "19:00",
        "greeting_template": "cultural",
        "reminder_template": "cultural"
    },
    # --- 二十四节气 ---
    "冬至": {
        "remind_days": [1],
        "greeting_time": "08:30",
        "greeting_template": "seasonal",
        "reminder_template": "seasonal"
    },
    "夏至": {
        "remind_days": [1],
        "greeting_time": "08:30",
        "greeting_template": "seasonal",
        "reminder_template": "seasonal"
    },
    "春分": {
        "remind_days": [1],
        "greeting_time": "09:00",
        "greeting_template": "seasonal",
        "reminder_template": "seasonal"
    },
    "秋分": {
        "remind_days": [1],
        "greeting_time": "09:00",
        "greeting_template": "seasonal",
        "reminder_template": "seasonal"
    },
    "立春": {
        "remind_days": [1],
        "greeting_time": "08:00",
        "greeting_template": "seasonal",
        "reminder_template": "seasonal"
    },
    "立夏": {
        "remind_days": [1],
        "greeting_time": "08:00",
        "greeting_template": "seasonal",
        "reminder_template": "seasonal"
    },
    "立秋": {
        "remind_days": [1],
        "greeting_time": "08:00",
        "greeting_template": "seasonal",
        "reminder_template": "seasonal"
    },
    "立冬": {
        "remind_days": [1],
        "greeting_time": "08:00",
        "greeting_template": "seasonal",
        "reminder_template": "seasonal"
    },
    # --- 其他节日 ---
    "劳动节": {
        "remind_days": [3, 1],
        "greeting_time": "09:00",
        "reminder_time": "19:00",
        "greeting_template": "modern",
        "reminder_template": "modern"
    },
    "儿童节": {
        "remind_days": [3, 1],
        "greeting_time": "10:00",
        "reminder_time": "18:00",
        "greeting_template": "cultural",
        "reminder_template": "cultural"
    },
    "教师节": {
        "remind_days": [3, 1],
        "greeting_time": "09:00",
        "reminder_time": "19:00",
        "greeting_template": "cultural",
        "reminder_template": "cultural"
    },
    "母亲节": {
        "remind_days": [3, 1],
        "greeting_time": "09:00",
        "reminder_time": "20:00",
        "greeting_template": "personal",
        "reminder_template": "personal"
    },
    "父亲节": {
        "remind_days": [3, 1],
        "greeting_time": "09:00",
        "reminder_time": "20:00",
        "greeting_template": "personal",
        "reminder_template": "personal"
    }
}
