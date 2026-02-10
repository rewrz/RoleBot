# -*- coding: utf-8 -*-

import asyncio
import json
import logging
import time
import random
import datetime
from typing import List, Dict, Any, TYPE_CHECKING

from config import PROACTIVE_MESSAGING_CONFIG
from tools.weather_tool import GetWeatherRun
# --- 新增：引入黄历工具 ---
from tools.almanac_tool import GetAlmanacRun
# --- 修改：引入新的 HolidayManager 和配置 ---
from holiday_manager import HolidayManager
from holiday_config import CUSTOM_HOLIDAYS, BUILTIN_HOLIDAY_PROMPTS, BUILTIN_LUNAR_REMINDERS, generate_reminder_prompt
from user_holiday_manager import UserHolidayManager

if TYPE_CHECKING:
    from xmpp_bot import OpenAI_XMPP_Bot


class ProactiveMessenger:
    """
    主动消息发送器。
    负责根据预设的定时任务，调用大模型生成内容，并主动发送给指定用户。
    """

    def __init__(self, bot: 'OpenAI_XMPP_Bot', chatbot):
        """
        初始化主动消息发送器。

        Args:
            bot: XMPP机器人实例，用于发送消息。
            chatbot: 聊天机器人实例，用于生成内容。
        """
        self.bot = bot
        self.chatbot = chatbot
        self.config = PROACTIVE_MESSAGING_CONFIG
        # --- 优化：在初始化时创建 HolidayManager 实例 ---
        self.holiday_manager = HolidayManager(CUSTOM_HOLIDAYS, BUILTIN_HOLIDAY_PROMPTS, BUILTIN_LUNAR_REMINDERS)
        self._tasks = []

    def start(self):
        """
        启动后台定时任务。
        """
        if not self.config.get("enabled", False):
            logging.info("主动消息功能未启用，跳过启动。")
            return

        tasks_config = self.config.get("tasks", [])
        if not tasks_config:
            logging.warning("未配置任何主动消息任务。")
            return

        for task_config in tasks_config:
            # --- 新增：检查单个任务是否启用 ---
            if not task_config.get("enabled", True):
                logging.info(f"主动消息任务 '{task_config.get('name', '未命名')}' 已被禁用，跳过启动。")
                continue

            task = asyncio.create_task(self._run_loop(task_config))
            self._tasks.append(task)
            logging.info(f"主动消息任务 '{task_config.get('name', '未命名')}' 已启动。")

        # --- 新增：启动节日事件调度器 ---
        holiday_task = asyncio.create_task(self._run_holiday_scheduler())
        self._tasks.append(holiday_task)
        logging.info("节日事件调度器已启动。")

    def stop(self):
        """
        停止并清理所有后台任务。
        """
        for task in self._tasks:
            if not task.done():
                task.cancel()
        self._tasks.clear()  # 清空任务列表
        logging.info(f"已取消并清理 {len(self._tasks)} 个主动消息任务。")

    async def _run_loop(self, task_config: Dict[str, Any]):
        """
        单个定时任务的循环。

        Args:
            task_config: 单个任务的配置字典。
        """
        def _calculate_sleep_for_aligned(interval: int) -> float:
            """
            计算到下一个对齐时间点的睡眠秒数。
            """
            now = datetime.datetime.now()
            # 计算从午夜零点开始，已经过去了多少秒
            seconds_since_midnight = (now - now.replace(hour=0, minute=0, second=0, microsecond=0)).total_seconds()
            # 计算当前时间点已经错过了多少个 interval 周期
            intervals_passed = seconds_since_midnight // interval
            # 计算下一个执行时间点应该是从午夜开始的第几个 interval
            next_interval_point = (intervals_passed + 1) * interval
            # 计算下一个执行时间点的 datetime 对象
            next_run_time = now.replace(hour=0, minute=0, second=0, microsecond=0) + datetime.timedelta(seconds=next_interval_point)
            
            # 如果计算出的下一个时间点比现在还早（通常在午夜交界处发生），则再加一个 interval
            if next_run_time < now:
                next_run_time += datetime.timedelta(seconds=interval)

            sleep_duration = (next_run_time - now).total_seconds()
            logging.info(f"任务 '{task_name}' 下次对齐执行时间: {next_run_time.strftime('%Y-%m-%d %H:%M:%S')}, 等待 {sleep_duration:.2f} 秒")
            return sleep_duration

        def _calculate_sleep_for_daily_at(time_str: str) -> float:
            """
            计算到下一个指定时间的睡眠秒数。
            """
            now = datetime.datetime.now()
            try:
                hour, minute = map(int, time_str.split(':'))
                next_run_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

                if next_run_time < now:
                    next_run_time += datetime.timedelta(days=1)

                sleep_duration = (next_run_time - now).total_seconds()
                logging.info(f"任务 '{task_name}' 下次执行时间: {next_run_time.strftime('%Y-%m-%d %H:%M:%S')}, 等待 {sleep_duration:.2f} 秒")
                return sleep_duration
            except (ValueError, TypeError):
                logging.error(f"任务 '{task_name}' 的 time_of_day 格式无效: '{time_str}'。应为 'HH:MM' 格式。任务将暂停24小时。")
                return 86400  # 暂停24小时

        task_name = task_config.get("name", "未命名")
        schedule_type = task_config.get("schedule_type", "interval") # 默认为 interval

        logging.info(f"任务 '{task_name}' 调度类型: {schedule_type}。")

        while True:
            try:
                if schedule_type == 'aligned':
                    interval = task_config.get("interval_seconds", 3600)
                    await asyncio.sleep(_calculate_sleep_for_aligned(interval))
                elif schedule_type == 'daily_at':
                    time_of_day = task_config.get("time_of_day")
                    await asyncio.sleep(_calculate_sleep_for_daily_at(time_of_day))
                elif schedule_type == 'random_interval':
                    interval = task_config.get("interval_seconds", 3600)
                    sleep_duration = random.uniform(0, interval)
                    logging.info(f"任务 '{task_name}' (随机模式) 将在 {sleep_duration:.2f} 秒后执行。")
                    await asyncio.sleep(sleep_duration)
                else: # 默认为 interval 类型
                    interval = task_config.get("interval_seconds", 3600)
                    await asyncio.sleep(interval)

                # --- 检查任务是否在活动时间范围内 ---
                active_hours = task_config.get("active_hours")
                if active_hours and isinstance(active_hours, list) and len(active_hours) == 2:
                    try:
                        now_time = datetime.datetime.now().time()
                        start_time = datetime.datetime.strptime(active_hours[0], "%H:%M").time()
                        end_time = datetime.datetime.strptime(active_hours[1], "%H:%M").time()

                        # 检查时间范围
                        if start_time <= end_time:
                            # 正常日间范围 (例如 07:00 - 23:00)
                            if not (start_time <= now_time <= end_time):
                                logging.info(f"任务 '{task_name}' 当前时间不在活动时间 {active_hours} 内，跳过执行。")
                                continue
                        else: # 跨午夜范围 (例如 22:00 - 07:00)
                            if not (now_time >= start_time or now_time <= end_time):
                                logging.info(f"任务 '{task_name}' 当前时间不在活动时间 {active_hours} 内，跳过执行。")
                                continue
                    except ValueError:
                        logging.warning(f"任务 '{task_name}' 的 active_hours 格式不正确，应为 ['HH:MM', 'HH:MM']，已忽略此限制。")

                logging.info(f"开始执行主动消息任务: {task_name}")
                await self.run_task(task_config)
            except asyncio.CancelledError:
                logging.info(f"主动消息任务 '{task_name}' 循环被取消。")
                break
            except Exception as e:
                logging.error(f"主动消息任务 '{task_name}' 循环出错: {e}")
                # 发生错误后，等待一个较短的时间再重试，避免快速失败循环
                await asyncio.sleep(60)

    async def run_task(self, task_config: Dict[str, Any]):
        """
        执行一次主动消息任务。

        Args:
            task_config: 单个任务的配置字典。
        """
        # 新的通用任务执行器
        await self._execute_generic_task(task_config)

    async def _execute_generic_task(self, task_config: Dict[str, Any]):
        """
        执行通用的、基于动作链的定时任务。
        """
        task_name = task_config.get("name", "未命名任务")
        target_jids: List[str] = task_config.get("target_jids", [])
        actions: List[Dict[str, Any]] = task_config.get("actions", [])

        if not target_jids:
            logging.warning(f"任务 '{task_name}' 未配置目标用户 (target_jids)，任务跳过。")
            return
        if not actions:
            logging.warning(f"任务 '{task_name}' 未配置任何动作 (actions)，任务跳过。")
            return

        # --- 重构：为每个目标用户独立执行动作链，以利用其上下文 ---
        for jid in target_jids:
            user_id = str(jid).split('/')[0]
            logging.info(f"开始为用户 {user_id} 执行任务 '{task_name}'...")
            last_result = ""
            final_response = ""
            
            try:
                for i, action in enumerate(actions, 1):
                    action_type = action.get("type")
                    logging.info(f"任务 '{task_name}' (用户: {user_id}): 正在执行第 {i} 个动作，类型: {action_type}")

                    if action_type == "llm_prompt":
                        prompt_template = action.get("prompt", "")
                        
                        # --- 统一替换所有占位符 ---
                        # 获取角色元数据
                        persona_metadata = self.chatbot.persona_manager.get_user_persona_info(user_id)
                        
                        # 使用 .replace() 方法进行安全的、独立的占位符替换
                        # 这样可以避免 .format() 因缺少部分占位符而报错的问题
                        prompt_template = prompt_template.replace("{last_result}", str(last_result))
                        prompt_template = prompt_template.replace("{user_name}", persona_metadata.get("user_name", "用户"))
                        prompt_template = prompt_template.replace("{user_nickname}", persona_metadata.get("user_nickname", "你"))
                        
                        logging.debug(f"任务 '{task_name}' (用户: {user_id}): 格式化后的prompt: {prompt_template[:200]}...")
                        
                        last_result = await self.chatbot.get_response(user_id, prompt_template, is_proactive_task=True)

                    elif action_type == "tool":
                        tool_name = action.get("tool_name")
                        params = action.get("params", {})
                        # 替换参数中的占位符
                        for key, value in params.items():
                            if isinstance(value, str):
                                params[key] = value.format(last_result=last_result)

                        if tool_name == "weather":
                            weather_tool = GetWeatherRun()
                            last_result = weather_tool.run(**params)
                        elif tool_name == "almanac":
                            almanac_tool = GetAlmanacRun()
                            last_result = almanac_tool.run(**params)
                        else:
                            raise ValueError(f"未知的工具名称: {tool_name}")

                    elif action_type == "dify_workflow":
                        workflow_name = action.get("workflow_name")
                        inputs = action.get("inputs", {})
                        query = action.get("query", "").format(last_result=last_result)

                        # 模拟调用 Dify 工作流的逻辑
                        # 注意：这里直接调用了 bot 内部的异步方法
                        last_result = await self.bot.call_dify_api(workflow_name, inputs, query)

                    else:
                        raise ValueError(f"未知的动作类型: {action_type}")

                    if not last_result or "抱歉" in str(last_result):
                        logging.warning(f"任务 '{task_name}' (用户: {user_id}) 在动作 {i} ({action_type}) 中止，因为结果为空或包含错误。")
                        # 中止当前用户的任务链，继续下一个用户
                        continue

                # 所有动作执行完毕，last_result 是最终结果
                final_response = last_result

                # 检查是否有有效回复
                if not final_response:
                    logging.warning(f"任务 '{task_name}' (用户: {user_id}) 未生成有效回复，跳过发送。")
                    continue

                # 【修改】不再需要手动注入，因为 get_response 已经处理了
                try:
                    logging.info(f"正在向 {jid} 主动发送任务 '{task_name}' 的结果...")
                    await self.bot.send_proactive_message(jid, final_response)
                except Exception as e:
                    logging.error(f"向用户 {jid} 发送任务 '{task_name}' 结果时出错: {e}")

            except Exception as e:
                logging.error(f"为用户 {user_id} 执行任务 '{task_name}' 时出错: {e}")
                # 继续处理下一个用户
                continue

    # --- 新增：处理临时提醒任务 ---
    async def add_temporary_task(self, delay_seconds: float, target_jid: str, message: str):
        """
        添加一个一次性的、临时的提醒任务。

        Args:
            delay_seconds: 发送消息前的延迟秒数。
            target_jid: 接收消息的目标JID。
            message: 提醒的核心内容。
        """
        logging.info(f"正在为 {target_jid} 安排一个临时提醒，将在 {delay_seconds:.1f} 秒后触发。")
        asyncio.create_task(self._run_temporary_task(delay_seconds, target_jid, message))

    async def _run_temporary_task(self, delay_seconds: float, target_jid: str, message: str):
        """
        执行单个临时任务的协程。
        """
        try:
            if delay_seconds > 0:
                await asyncio.sleep(delay_seconds)
            
            user_id = str(target_jid).split('/')[0]
            
            # 让大模型将提醒内容包装成友好的话语
            # 使用角色卡配置动态生成提醒提示词
            persona_metadata = self.chatbot.persona_manager.get_user_persona_info(user_id)
            reminder_prompt = generate_reminder_prompt(message, reminder_type="general", persona_metadata=persona_metadata)

            # 直接使用真实用户ID调用 get_response，并标记为主动任务
            # 这样可以正确加载用户的角色和会话上下文，同时让 get_response 知道这是一个特殊任务
            # 而不是普通的用户消息，从而进行相应的处理（例如，不将原始prompt作为用户消息存入历史）。
            logging.info(f"临时提醒任务正在为用户 {user_id} 生成回复...")
            ai_response = await self.chatbot.get_response(user_id, reminder_prompt, is_proactive_task=True)

            # 发送原始消息，避免延迟或失败
            origin_message = "ℹ️ 原始提醒内容：" + message
            await self.bot.send_proactive_message(target_jid, origin_message)

            if ai_response and "抱歉" not in ai_response and "服务暂时不可用" not in ai_response:
                # --- 修改：将提醒消息作为新一轮对话注入历史 ---
                try:
                    # 模拟一个系统/用户提示
                    internal_prompt = f"[执行提醒任务，内容：'{message}']"
                    self.chatbot.sessions[user_id].append({"role": "user", "content": internal_prompt})
                    self.chatbot.sessions[user_id].append({"role": "assistant", "content": ai_response})
                    logging.info(f"已将临时提醒作为新一轮对话注入到用户 {user_id} 的会话历史。")
                except Exception as e:
                    logging.error(f"注入临时提醒到会话历史失败 (用户: {target_jid}): {e}")
                logging.info(f"正在向 {target_jid} 发送临时提醒...")
                await self.bot.send_proactive_message(target_jid, ("⏰：" + ai_response))
            else:
                logging.warning(f"临时提醒任务生成内容失败，AI返回: {ai_response}")

        except Exception as e:
            logging.error(f"执行临时提醒任务时出错: {e}")

    # --- 新增：节日事件调度器 ---
    async def _run_holiday_scheduler(self):
        """
        节日调度器 - 为每个用户单独检查节日
        """
        user_holiday_manager = UserHolidayManager()

        # 获取目标用户列表
        target_jids = self.config.get("holiday_target_jids")
        if not target_jids and self.config.get("tasks"):
            target_jids = self.config["tasks"][0].get("target_jids", [])

        if not target_jids:
            logging.warning("未配置节日事件的目标用户 (holiday_target_jids)，节日功能将不会发送消息。")
            return

        while True:
            try:
                # 计算到第二天凌晨的睡眠时间
                now = datetime.datetime.now()
                tomorrow = now.date() + datetime.timedelta(days=1)
                next_run_time = datetime.datetime.combine(tomorrow, datetime.time(0, 1))
                sleep_seconds = (next_run_time - now).total_seconds()
                logging.info(f"节日调度器下次检查时间: {next_run_time.strftime('%Y-%m-%d %H:%M:%S')}, 等待 {sleep_seconds:.2f} 秒")
                await asyncio.sleep(sleep_seconds)

                # 检查日期
                today = datetime.date.today()
                logging.info(f"节日调度器开始检查日期: {today.strftime('%Y-%m-%d')}")

                # 为每个用户单独检查节日
                for jid in target_jids:
                    user_id = str(jid).split('/')[0]

                    try:
                        # 获取该用户的节日配置
                        user_holidays = user_holiday_manager.get_user_holidays(user_id)

                        if not user_holidays:
                            logging.debug(f"用户 {user_id} 未配置个人节日")
                            continue

                        # 为该用户创建个性化的节日管理器
                        user_holiday_manager_instance = HolidayManager(
                            custom_holidays=user_holidays,
                            builtin_holiday_prompts=BUILTIN_HOLIDAY_PROMPTS,
                            builtin_lunar_reminders=BUILTIN_LUNAR_REMINDERS
                        )

                        # 获取目标用户的角色元数据
                        persona_metadata = self.chatbot.persona_manager.get_user_persona_info(user_id)
                        logging.info(f"使用角色卡元数据: {persona_metadata}")

                        # 获取该用户的节日事件
                        user_events = user_holiday_manager_instance.get_events_for_date(today, persona_metadata=persona_metadata)

                        if user_events:
                            logging.info(f"为用户 {user_id} 检测到 {len(user_events)} 个节日事件")

                            # 为每个事件安排发送任务
                            for event in user_events:
                                asyncio.create_task(
                                    self._schedule_user_holiday_event(event, jid, persona_metadata)
                                )
                        else:
                            logging.debug(f"用户 {user_id} 今天没有节日事件")

                    except Exception as e:
                        logging.error(f"为用户 {user_id} 检查节日事件失败: {e}")
                        continue

            except asyncio.CancelledError:
                logging.info("节日事件调度器被取消。")
                break
            except Exception as e:
                logging.error(f"节日事件调度器循环出错: {e}")
                await asyncio.sleep(3600)  # 出错后等待1小时

    async def _schedule_holiday_event_group(self, event_group: List[Dict[str, Any]], target_jids: List[str]):
        """
        根据事件组中指定的时间，计算延迟并执行合并后的节日事件。

        Args:
            event_group: 从 HolidayManager 获取的、属于同一发送时间的事件列表。
            target_jids: 目标用户JID列表。
        """
        try:
            # 同一组的发送时间都一样，取第一个即可
            send_time_str = event_group[0].get("send_time", "09:00")
            now = datetime.datetime.now()
            
            hour, minute = map(int, send_time_str.split(':'))
            send_datetime = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

            # 计算延迟时间
            delay_seconds = (send_datetime - now).total_seconds()

            if delay_seconds < 0:
                logging.warning(f"节日事件组（发送时间 {send_time_str}）已过，将立即发送。")
                delay_seconds = 0
            
            event_names = ", ".join([e['name'] for e in event_group])
            logging.info(f"已安排节日事件组 [{event_names}] 在 {send_datetime.strftime('%H:%M:%S')} 发送 (延迟 {delay_seconds:.2f} 秒)。")
            
            await asyncio.sleep(delay_seconds)

            # 时间到，执行任务
            logging.info(f"开始执行节日事件组: [{event_names}]")

            # --- 构造合并后的 Prompt ---
            # 获取当前激活角色卡的元数据
            persona_metadata = self.get_persona_metadata()
            assistant_name = persona_metadata.get("assistant_name", "助手")
            user_name = persona_metadata.get("user_name", "用户")
            user_nickname = persona_metadata.get("user_nickname", "用户")

            combined_prompt_intro = f"今天是个特别的日子，有以下事件发生：{event_names}。请你以{assistant_name}的口吻，给{user_name}（或{user_nickname}）一个合适的祝福或提醒。"

            event_details = []
            for i, event in enumerate(event_group, 1):
                event_details.append(f"事件{i}：\n- 名称：{event['name']}\n- 类型：{event['event_type']}\n- 具体要求：{event['prompt']}")

            final_prompt = combined_prompt_intro + "\n\n# 事件参考详情\n" + "\n\n".join(event_details)
            # --- 构造结束 ---

            holiday_task_config = {
                "name": f"合并节日事件 - [{event_names}]",
                "target_jids": target_jids,
                "actions": [
                    {
                        "type": "llm_prompt",
                        "prompt": final_prompt
                    }
                ]
            }
            await self._execute_generic_task(holiday_task_config)

        except Exception as e:
            logging.error(f"安排或执行节日事件组时出错: {e}")

    async def _schedule_user_holiday_event(self, event: Dict[str, Any], target_jid: str, persona_metadata: dict):
        """
        为特定用户安排节日事件

        Args:
            event: 节日事件数据
            target_jid: 目标用户JID
            persona_metadata: 角色卡元数据
        """
        try:
            event_name = event.get("name", "未知节日")
            send_time_str = event.get("send_time", "09:00")
            now = datetime.datetime.now()

            # 解析发送时间
            hour, minute = map(int, send_time_str.split(':'))
            send_datetime = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

            # 计算延迟时间
            delay_seconds = (send_datetime - now).total_seconds()

            if delay_seconds < 0:
                logging.warning(f"节日事件 '{event_name}' 发送时间已过，将立即发送。")
                delay_seconds = 0

            logging.info(f"已安排用户节日事件 '{event_name}' 在 {send_datetime.strftime('%H:%M:%S')} 发送 (延迟 {delay_seconds:.2f} 秒)。")

            await asyncio.sleep(delay_seconds)

            # 时间到，发送节日消息
            logging.info(f"开始发送用户节日事件: {event_name} -> {target_jid}")

            # 构造节日任务配置
            holiday_task_config = {
                "name": f"用户节日事件 - {event_name}",
                "target_jids": [target_jid],
                "actions": [
                    {
                        "type": "llm_prompt",
                        "prompt": event.get("prompt", "")
                    }
                ]
            }

            # 执行节日任务
            await self._execute_generic_task(holiday_task_config)

        except Exception as e:
            logging.error(f"安排或执行用户节日事件时出错: {e}")
