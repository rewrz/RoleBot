# -*- coding: utf-8 -*-

import datetime
import logging
from typing import List, Dict, Any

from lunar_python import Lunar, Solar
from holiday_config import CUSTOM_HOLIDAYS, BUILTIN_HOLIDAY_PROMPTS, BUILTIN_LUNAR_REMINDERS, generate_holiday_prompt, generate_reminder_prompt


class HolidayManager:
    """
    节日和纪念日管理器。
    使用 lunar-python 库，负责计算指定日期的节日事件（提醒和祝福）。
    它会结合处理 `holiday_config.py` 中的自定义节日和 lunar-python 的内置节日。
    """

    def __init__(self, custom_holidays: List[Dict[str, Any]], builtin_holiday_prompts: Dict[str, Any], builtin_lunar_reminders: Dict[int, Any]):
        """
        初始化 HolidayManager。

        Args:
            custom_holidays: 从 holiday_config.py 加载的自定义节日列表。
            builtin_holiday_prompts: 从 holiday_config.py 加载的内置节日Prompt配置。
            builtin_lunar_reminders: 从 holiday_config.py 加载的内置农历提醒配置。
        """
        self.custom_holidays = custom_holidays
        self.builtin_holiday_prompts = builtin_holiday_prompts
        self.builtin_lunar_reminders = builtin_lunar_reminders

    def get_events_for_date(self, check_date: datetime.date, persona_metadata: dict = None) -> List[Dict[str, Any]]:
        """
        获取指定日期的所有节日相关事件。

        Args:
            check_date: 要检查的公历日期。
            persona_metadata: 角色元数据，用于生成个性化提示词。

        Returns:
            一个事件列表，每个事件是一个包含事件类型、名称和Prompt的字典。
        """
        events = []
        year = check_date.year

        # --- 1. 处理自定义节日 (生日, 纪念日等) ---
        for holiday_name, holiday_config in self.custom_holidays.items():
            holiday_date = None

            # 计算自定义节日的公历日期
            if holiday_config["type"] == "solar":
                holiday_date = datetime.date(year, holiday_config["month"], holiday_config["day"])
            elif holiday_config["type"] == "lunar":
                try:
                    lunar_holiday = Lunar.fromYmd(year, holiday_config["month"], holiday_config["day"])
                    solar_obj = lunar_holiday.getSolar()
                    holiday_date = datetime.date(solar_obj.getYear(), solar_obj.getMonth(), solar_obj.getDay())
                except ValueError:
                    logging.warning(f"无法计算节日 '{holiday_name}' 的日期，可能当年不存在此农历日期（如闰月）。")
                    continue

            if not holiday_date:
                continue

            # 添加节日名称到配置中
            holiday_config["name"] = holiday_name
            self._check_and_add_events(check_date, holiday_date, holiday_config, events, persona_metadata)

        # --- 2. 处理 lunar-python 内置的节日 ---
        # 获取当天对应的 Solar 和 Lunar 对象
        # 【修复】将 date 对象转换为 datetime 对象，避免 lunar_python 内部报错
        check_datetime = datetime.datetime.combine(check_date, datetime.time.min)
        solar_today = Solar.fromDate(check_datetime)
        lunar_today = solar_today.getLunar()

        # 获取所有内置节日名称（传统节日 + 节气 + 其他节日）
        # lunar-python 返回的是简体中文名
        all_builtin_festivals = (
            lunar_today.getFestivals() +
            lunar_today.getOtherFestivals() +
            [lunar_today.getJieQi()]  # getJieQi() 返回单个节气名或空
        )

        for festival_name in all_builtin_festivals:
            if not festival_name:
                continue

            # 检查这个内置节日是否在我们的配置中
            if festival_name in self.builtin_holiday_prompts:
                holiday_config = self.builtin_holiday_prompts[festival_name]
                holiday_config["name"] = festival_name # 补充name字段
                holiday_date = check_date
                self._check_and_add_events(check_date, holiday_date, holiday_config, events, persona_metadata)

        # --- 3. 处理内置节日的【提醒】 ---
        # 我们需要检查未来几天是否是某个内置节日
        # 检查未来最长提醒天数（例如，如果最长是提前7天提醒，就检查未来7天）
        max_remind_days = max(
            day for cfg in self.builtin_holiday_prompts.values() for day in cfg.get("remind_days", [])
        ) if self.builtin_holiday_prompts else 0

        for days_in_future in range(1, max_remind_days + 1):
            future_date = check_date + datetime.timedelta(days=days_in_future)
            # 同样需要将 date 对象转换为 datetime 对象
            future_datetime = datetime.datetime.combine(future_date, datetime.time.min)
            solar_future = Solar.fromDate(future_datetime)
            lunar_future = solar_future.getLunar()
            
            future_festivals = (
                lunar_future.getFestivals() +
                lunar_future.getOtherFestivals() +
                [lunar_future.getJieQi()]
            )

            for festival_name in future_festivals:
                if festival_name and festival_name in self.builtin_holiday_prompts:
                    holiday_config = self.builtin_holiday_prompts[festival_name]
                    holiday_config["name"] = festival_name

                    # 检查今天是否是这个未来节日的提醒日
                    if days_in_future in holiday_config.get("remind_days", []):
                         self._check_and_add_events(check_date, future_date, holiday_config, events, persona_metadata)

        # --- 4. 处理内置农历提醒 (初一、十五) ---
        tomorrow_date = check_date + datetime.timedelta(days=1)
        tomorrow_datetime = datetime.datetime.combine(tomorrow_date, datetime.time.min)
        solar_tomorrow = Solar.fromDate(tomorrow_datetime)
        lunar_tomorrow = solar_tomorrow.getLunar()
        lunar_day_tomorrow = lunar_tomorrow.getDay()

        # 查找对应的中文节日名称
        lunar_day_names = {1: "初一", 15: "十五"}
        reminder_name = lunar_day_names.get(lunar_day_tomorrow)

        if reminder_name and reminder_name in self.builtin_lunar_reminders:
            reminder_config = self.builtin_lunar_reminders[reminder_name]

            # 检查是否有提醒配置
            if "reminder_template" in reminder_config and "reminder_time" in reminder_config:
                # 生成提醒事件 - 使用临时提醒模板系统
                reminder_type = reminder_config.get("reminder_template", "general")
                prompt = generate_reminder_prompt(
                    message=f"明天是农历{reminder_name}，请提醒用户。",
                    reminder_type=reminder_type,
                    persona_metadata=persona_metadata
                )
                events.append({
                    "event_type": "reminder",
                    "name": f"明日{reminder_name}",
                    "prompt": prompt,
                    "send_time": reminder_config.get("reminder_time", "20:00")
                })
                logging.info(f"检测到提醒事件：明天是农历 '{reminder_name}'。")

            # 检查是否有祝福配置（只有当天才是农历日期时才生成祝福）
            if "greeting_template" in reminder_config and "greeting_time" in reminder_config:
                # 检查今天是否是农历节日当天
                today_lunar_day = lunar_today.getDay()
                today_lunar_name = lunar_day_names.get(today_lunar_day)
                if today_lunar_name == reminder_name:
                    # 生成当天祝福事件
                    prompt = generate_holiday_prompt(
                        holiday_name=f"农历{reminder_name}",
                        template_type=reminder_config.get("greeting_template", "seasonal"),
                        is_reminder=False,
                        persona_metadata=persona_metadata
                    )
                    events.append({
                        "event_type": "greeting",
                        "name": f"农历{reminder_name}",
                        "prompt": prompt,
                        "send_time": reminder_config.get("greeting_time", "09:00")
                    })
                    logging.info(f"检测到祝福事件：今天是农历 '{reminder_name}'。")
        return events

    def _check_and_add_events(self, check_date: datetime.date, holiday_date: datetime.date, holiday_config: Dict, events: List, persona_metadata: dict = None) -> bool:
        """辅助函数，检查并添加祝福或提醒事件。如果成功添加了事件，则返回 True。"""
        holiday_name = holiday_config["name"]

        # 检查当天是否是节日当天
        if check_date == holiday_date:
            # 支持新的模板系统和旧的硬编码系统
            if "greeting_template" in holiday_config:
                # 使用新的模板系统
                template_type = holiday_config.get("greeting_template", "traditional")
                prompt = generate_holiday_prompt(holiday_name, template_type, is_reminder=False, persona_metadata=persona_metadata)
            elif "greeting_prompt_template" in holiday_config:
                # 使用旧的硬编码系统（向后兼容）
                prompt = holiday_config.get("greeting_prompt_template", "").format(holiday_name=holiday_name)
            else:
                prompt = None

            if prompt:
                send_time_str = holiday_config.get("greeting_time", "09:00")  # 默认早上9点
                events.append({
                    "event_type": "greeting",
                    "name": holiday_name,
                    "prompt": prompt,
                    "send_time": send_time_str
                })
                logging.info(f"检测到祝福事件：今天是 '{holiday_name}'。")
                return True  # 成功添加事件

        # 检查当天是否是提醒日
        if "remind_days" in holiday_config and holiday_config["remind_days"]:
            for remind_day in holiday_config["remind_days"]:
                reminder_date = holiday_date - datetime.timedelta(days=remind_day)
                if check_date == reminder_date:
                    days_left = (holiday_date - check_date).days

                    # 支持新的模板系统和旧的硬编码系统
                    if "reminder_template" in holiday_config:
                        # 使用新的模板系统
                        template_type = holiday_config.get("reminder_template", "traditional")
                        prompt = generate_holiday_prompt(holiday_name, template_type, is_reminder=True, days_left=days_left, persona_metadata=persona_metadata)
                    elif "reminder_prompt_template" in holiday_config:
                        # 使用旧的硬编码系统（向后兼容）
                        prompt = holiday_config.get("reminder_prompt_template", "").format(
                            days_left=days_left, holiday_name=holiday_name
                        )
                    else:
                        prompt = None

                    if prompt:
                        send_time_str = holiday_config.get("reminder_time", "20:00")  # 默认晚上8点
                        events.append({
                            "event_type": "reminder",
                            "name": f"{holiday_name} ({days_left}天后)",
                            "prompt": prompt,
                            "send_time": send_time_str
                        })
                        logging.info(f"检测到提醒事件：距离 '{holiday_name}' 还有 {days_left} 天。")
                        return True # 成功添加事件

        return False # 未添加事件
