# -*- coding: utf-8 -*-

import time
import logging
import asyncio
import re
import datetime as dt
from collections import defaultdict
from typing import Dict, List, Optional, Tuple, Any
from openai import AsyncOpenAI, APIError, RateLimitError
from config import (
    OPENAI_API_CONFIGS, DEFAULT_OPENAI_API_NAME,
    API_HEALTH_CHECK_INTERVAL, API_FAILURE_THRESHOLD, API_RECOVERY_THRESHOLD,
    SESSION_SUMMARY_TRIGGER_ROUNDS, ROUNDS_TO_KEEP_AFTER_SUMMARY, MAX_SUMMARY_LENGTH,
    API_COOLDOWN_PERIOD,
    # 引入新的角色配置
    PERSONAS, ACTIVE_PERSONA_NAME,
    # 向后兼容的旧配置
    OPENAI_API_KEY, OPENAI_API_BASE_URL, OPENAI_MODEL
)
from user_persona_manager import UserPersonaManager
from lunar_python import Solar
from session_persistence import SessionPersistenceManager

class MemorySummaryError(Exception):
    """记忆总结失败的异常"""
    pass

class OpenAIAPIManager:
    """
    OpenAI API管理器，支持多API配置和自动切换。
    """

    def __init__(self):
        """
        初始化API管理器。
        """
        self.api_configs = {}
        self.api_stats = {}
        self.current_api_name = None
        self.client = None

        # 初始化API配置
        self._initialize_api_configs()

        # 启动健康检查任务
        self._start_health_check()

    def _initialize_api_configs(self):
        """
        初始化API配置，支持新旧配置格式。
        """
        # 检查是否有新格式的多API配置
        if OPENAI_API_CONFIGS and len(OPENAI_API_CONFIGS) > 0:
            for config in OPENAI_API_CONFIGS:
                if config.get("enabled", True):
                    name = config["name"]
                    self.api_configs[name] = config.copy()
                    self.api_stats[name] = {
                        "failure_count": 0,
                        "success_count": 0,
                        "last_failure": 0,
                        "last_success": 0,
                        "available": True,
                        "unavailable_until": 0  # 记录API被禁用的时间点
                    }
        # 向后兼容：如果使用了旧的配置方式
        elif OPENAI_API_KEY and OPENAI_API_BASE_URL:
            self.api_configs["default"] = {
                "name": "default",
                "api_key": OPENAI_API_KEY,
                "base_url": OPENAI_API_BASE_URL,
                "model": OPENAI_MODEL or "gpt-3.5-turbo",
                "weight": 10,
                "enabled": True
            }
            self.api_stats["default"] = {
                "failure_count": 0,
                "success_count": 0,
                "last_failure": 0,
                "last_success": 0,
                "available": True,
                "unavailable_until": 0  # 记录API被禁用的时间点
            }

        if not self.api_configs:
            raise ValueError("没有找到有效的OpenAI API配置，请检查config.py文件")

        # 选择当前使用的API
        self._select_current_api()

    def _select_current_api(self):
        """
        选择当前使用的API，按优先级和可用性。
        """
        available_apis = []

        for name, config in self.api_configs.items():
            if self.api_stats[name]["available"]:
                available_apis.append((name, config.get("weight", 1)))

        if not available_apis:
            # 如果没有可用API，选择失败次数最少的API
            available_apis = [(name, config.get("weight", 1))
                            for name, config in self.api_configs.items()]

        if available_apis:
            # 按权重排序，选择优先级最高的API
            available_apis.sort(key=lambda x: x[1], reverse=True)
            selected_name = available_apis[0][0]

            if selected_name != self.current_api_name:
                self.current_api_name = selected_name
                self._update_client()
                logging.info(f"切换到API: {selected_name}")

    def _update_client(self):
        """
        更新OpenAI客户端。
        """
        if self.current_api_name and self.current_api_name in self.api_configs:
            config = self.api_configs[self.current_api_name]
            self.client = AsyncOpenAI(
                api_key=config["api_key"],
                base_url=config["base_url"]
            )

    def _start_health_check(self):
        """
        启动API健康检查任务。
        """
        # 这里暂时不启动异步任务，因为需要在主事件循环中运行
        pass

    def get_current_api_info(self) -> Dict:
        """
        获取当前API信息。

        Returns:
            当前API的配置信息
        """
        if self.current_api_name and self.current_api_name in self.api_configs:
            config = self.api_configs[self.current_api_name]
            stats = self.api_stats[self.current_api_name]
            return {
                "name": self.current_api_name,
                "model": config.get("model"),
                "base_url": config.get("base_url"),
                "available": stats["available"],
                "failure_count": stats["failure_count"],
                "success_count": stats["success_count"]
            }
        return {}

    def record_api_call(self, success: bool, api_name: str = None):
        """
        记录API调用结果。

        Args:
            success: 调用是否成功
            api_name: API名称，如果为None则使用当前API
        """
        if api_name is None:
            api_name = self.current_api_name

        if api_name and api_name in self.api_stats:
            stats = self.api_stats[api_name]
            current_time = time.time()

            if success:
                stats["success_count"] += 1
                stats["last_success"] = current_time
                # 检查是否应该恢复API可用性
                if (stats["failure_count"] >= API_FAILURE_THRESHOLD and
                    stats["success_count"] >= API_RECOVERY_THRESHOLD):
                    stats["available"] = True
                    stats["failure_count"] = 0
                    logging.info(f"API {api_name} 恢复正常")
            else:
                stats["failure_count"] += 1
                stats["last_failure"] = current_time
                # 检查是否应该标记API不可用
                if stats["failure_count"] >= API_FAILURE_THRESHOLD:
                    if stats["available"]: # 仅在状态从未启用变到禁用时记录日志和设置时间
                        logging.warning(f"API {api_name} 暂时不可用，将禁用 {API_COOLDOWN_PERIOD} 秒。")
                        stats["available"] = False
                        # 设置冷却时间
                        stats["unavailable_until"] = current_time + API_COOLDOWN_PERIOD

            # 如果当前API不可用，选择新的API
            if not stats["available"]:
                self._select_current_api()

    async def check_api_health(self, api_name: str) -> bool:
        """
        检查指定API的健康状态。
        此版本使用免费的 models.list 端点，以避免消耗额度。
        """
        if api_name not in self.api_configs:
            return False

        config = self.api_configs[api_name]

        try:
            # 创建一个临时的、专用于健康检查的客户端
            test_client = AsyncOpenAI(
                api_key=config["api_key"],
                base_url=config["base_url"]
            )

            # 调用 models.list() 而不是 chat.completions.create()
            await test_client.models.list(timeout=10.0)

            # 如果上面的调用没有抛出异常，就说明API是健康的
            logging.info(f"API {api_name} 健康检查成功。")
            return True

        except Exception as e:
            logging.warning(f"API {api_name} 健康检查失败: {e}")
            return False

    def get_available_apis(self) -> List[str]:
        """
        获取所有可用API的名称。

        Returns:
            可用API名称列表
        """
        return [name for name, stats in self.api_stats.items() if stats["available"]]

    def get_all_available_apis_sorted(self) -> List[Dict]:
        """
        获取所有标记为可用的API配置，并按权重排序。

        Returns:
            按权重降序排列的可用API配置列表。
        """
        available_apis = []
        for name, config in self.api_configs.items():
            # 检查API是否被标记为可用
            if self.api_stats.get(name, {}).get("available", False):
                # 检查是否在冷却期
                unavailable_until = self.api_stats.get(name, {}).get("unavailable_until", 0)
                if time.time() > unavailable_until:
                    available_apis.append(config)
                else:
                    logging.debug(f"API {name} 仍在冷却期，跳过本次尝试。")

        if not available_apis:
            # 如果所有API都不可用（例如，都失败了），则返回所有API，让循环去尝试
            logging.warning("所有API都被标记为不可用或在冷却期。将尝试所有已配置的API。")
            return sorted(
                list(self.api_configs.values()),
                key=lambda x: x.get("weight", 1),
                reverse=True
            )

        # 按权重降序排序
        available_apis.sort(
            key=lambda x: x.get("weight", 1),
            reverse=True
        )
        logging.info(f"找到 {len(available_apis)} 个可用API，将按顺序尝试。")
        return available_apis

    def switch_to_api(self, api_name: str) -> bool:
        """
        手动切换到指定API。

        Args:
            api_name: 目标API名称

        Returns:
            是否切换成功
        """
        if api_name in self.api_configs and self.api_stats[api_name]["available"]:
            self.current_api_name = api_name
            self._update_client()
            logging.info(f"手动切换到API: {api_name}")
            return True
        return False


class OpenAIChatBot:
    """
    一个使用OpenAI API并能通过滚动总结实现长期记忆的聊天机器人。
    支持多API配置和自动切换。
    """
    
    def __init__(self, persona_manager: UserPersonaManager):
        """
        初始化方法，设置OpenAI客户端和会话数据结构。
        """
        # 初始化API管理器
        self.api_manager = OpenAIAPIManager()
    
        # 初始化推理管理器和用户偏好管理器
        self.reasoning_manager = ReasoningManager()
        self.preference_manager = UserPreferenceManager()

        # 初始化会话持久化管理器
        self.persistence_manager = SessionPersistenceManager()
    
        # 使用外部传入的、唯一的角色管理器实例
        self.persona_manager = persona_manager

        # 会话数据结构
        self.sessions: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        self.user_activity: Dict[str, float] = {}
        
        # 追踪内存中会话所属的角色
        # key: user_id, value: persona_name
        self.session_personas: Dict[str, str] = {}

        # 全局默认角色（向后兼容）
        if ACTIVE_PERSONA_NAME not in PERSONAS:
            raise ValueError(
                f"配置错误：当前激活的角色 '{ACTIVE_PERSONA_NAME}' 在 PERSONAS 中未定义。"
            )
        self.default_persona = PERSONAS[ACTIVE_PERSONA_NAME]
        logging.info(f"已成功加载默认角色卡: {ACTIVE_PERSONA_NAME}")

        # 计算触发总结的消息数量（1轮=用户+助手=2条消息）
        self.summary_trigger_count = SESSION_SUMMARY_TRIGGER_ROUNDS * 2

        # 最大会话数量限制，防止内存泄露
        self.max_sessions = 1000

        # 用户活动过期时间（秒）
        self.user_activity_expiry = 7 * 24 * 3600  # 7天

        # 用于管理后台任务的列表
        self._async_tasks = []
        
        # 存储用户的初始系统提示词，用于记忆管理
        self.initial_system_prompts: Dict[str, str] = {}
        
        # 存储用户的上下文信息（用于占位符替换）
        self._context_info: Dict[str, dict] = {}

        # 动态对话引擎（可选）
        self.dialogue_engine = None
        try:
            from dynamic_dialogue import create_engine
            self.dialogue_engine = create_engine()
            logging.info("动态对话引擎已启用")
        except ImportError as e:
            logging.info(f"动态对话模块不可用，将使用传统模式: {e}")
        except Exception as e:
            logging.error(f"初始化动态对话引擎失败: {e}")

    def start_async_tasks(self):
        """
        启动异步任务，如API健康检查循环。
        必须在事件循环运行时调用此方法。
        """
        # 先停止任何可能存在的旧任务
        self.stop_async_tasks()

        try:
            # 启动API健康检查任务
            task = asyncio.create_task(self._api_health_check_loop())
            self._async_tasks.append(task)
            logging.info("已启动API健康检查任务")
        except RuntimeError as e:
            logging.error(f"启动聊天机器人异步任务失败: {e}")

    def stop_async_tasks(self):
        """
        停止并清理所有由 OpenAIChatBot 管理的后台任务。
        """
        if not self._async_tasks:
            return
        for task in self._async_tasks:
            if not task.done():
                task.cancel()
        logging.info(f"已取消并清理 {len(self._async_tasks)} 个聊天机器人后台任务。")
        self._async_tasks.clear()

    def _extract_current_attributes(self, system_prompt: str, persona_name: str) -> Dict[str, Any]:
        """
        从系统提示词中提取当前角色状态

        Args:
            system_prompt: 系统提示词内容
            persona_name: 角色名称

        Returns:
            Dict[str, Any]: 当前角色属性字典
        """
        try:
            # 获取角色配置
            if persona_name not in PERSONAS:
                logging.warning(f"角色 {persona_name} 不存在，无法提取状态")
                return {}

            persona_config = PERSONAS[persona_name]
            dynamic_attributes = persona_config.get("dynamic_attributes", {})

            if not dynamic_attributes:
                logging.warning(f"角色 {persona_name} 没有动态属性配置")
                return {}

            # 查找角色状态部分
            state_pattern = r'--- 角色状态 ---\n(.*?)(?=\s*###|\n\n---|\n---|$|```)'
            state_match = re.search(state_pattern, system_prompt, re.DOTALL)

            if not state_match:
                logging.warning(f"在系统提示词中未找到角色状态部分，将使用初始值。")
                # 返回初始属性值
                initial_attributes = {}
                for attr_name, attr_config in dynamic_attributes.items():
                    initial_attributes[attr_name] = attr_config.get("initial_value", 0)
                return initial_attributes

            state_section = state_match.group(1)
            current_attributes = {}

            # 解析每一行属性
            for line in state_section.split('\n'):
                # 使用更健壮的正则表达式，只匹配属性名和数值，忽略后面的 "[...]"
                # 格式: "- 属性名: 数值 [...]" 或 "- 属性名: 数值"
                match = re.match(r'^\s*-\s*([^:]+?)\s*:\s*(\d+)', line.strip())

                if match:
                    attr_name = match.group(1).strip()
                    attr_value = int(match.group(2))

                    # 验证属性名是否在配置中
                    if attr_name in dynamic_attributes:
                        current_attributes[attr_name] = attr_value
                        logging.info(f"提取到属性 {attr_name}: {attr_value}")
                    else:
                        logging.warning(f"未知属性 {attr_name}，忽略")
            
            # 确保所有必需属性都有值，缺失的用初始值补充
            for attr_name, attr_config in dynamic_attributes.items():
                if attr_name not in current_attributes:
                    current_attributes[attr_name] = attr_config.get("initial_value", 0)
                    logging.info(f"属性 {attr_name} 使用初始值: {current_attributes[attr_name]}")

            logging.info(f"成功提取角色 {persona_name} 的当前状态: {current_attributes}")
            return current_attributes

        except Exception as e:
            logging.error(f"提取角色状态失败: {e}")
            # 返回空字典，让动态对话引擎使用默认行为
            return {}

    def _get_chinese_time_info(self, user_id: str = None) -> str:
        """
        获取中文格式的时间信息，包括公历、农历、星期和节日。
        
        Args:
            user_id: 用户ID，用于获取用户特定的节日信息
            
        Returns:
            中文格式的时间字符串
        """
        try:
            now = dt.datetime.now()
            solar_today = Solar.fromDate(now)
            lunar_today = solar_today.getLunar()
            
            # 格式化公历时间（更自然的表达）
            hour = now.hour
            if 6 <= hour < 12:
                time_period = "上午"
            elif 12 <= hour < 18:
                time_period = "下午"
            elif 18 <= hour < 24:
                time_period = "晚上"
            else:
                time_period = "凌晨"
            
            # 格式化为更自然的时间表达
            solar_str = now.strftime("%Y年%m月%d日")
            time_str = now.strftime("%H点%M分%S秒")
            
            # 获取星期几
            weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
            weekday_str = weekdays[now.weekday()]
            
            # 格式化农历时间
            lunar_str = f"农历{lunar_today.getMonthInChinese()}月{lunar_today.getDayInChinese()}"
            
            # 获取节日和节气信息
            festival_info = ""
            try:
                # 1. 获取全局公共节日（传统节日、节气、现代节日等）
                from holiday_manager import HolidayManager
                from holiday_config import CUSTOM_HOLIDAYS, BUILTIN_HOLIDAY_PROMPTS, BUILTIN_LUNAR_REMINDERS
                
                # 使用空的CUSTOM_HOLIDAYS获取公共节日
                public_holiday_manager = HolidayManager({}, BUILTIN_HOLIDAY_PROMPTS, BUILTIN_LUNAR_REMINDERS)
                public_events = public_holiday_manager.get_events_for_date(now.date())
                
                # 2. 获取用户特定节日（生日、纪念日等）
                user_events = []
                if user_id:
                    try:
                        from user_holiday_manager import UserHolidayManager
                        user_holiday_manager = UserHolidayManager()
                        user_holidays = user_holiday_manager.get_user_holidays(user_id)
                        
                        if user_holidays:
                            # 为用户创建节日管理器
                            user_holiday_manager_instance = HolidayManager(
                                user_holidays, BUILTIN_HOLIDAY_PROMPTS, BUILTIN_LUNAR_REMINDERS
                            )
                            user_events = user_holiday_manager_instance.get_events_for_date(now.date())
                    except Exception as e:
                        logging.warning(f"获取用户 {user_id} 节日信息失败: {e}")
                
                # 3. 合并所有节日事件
                all_events = public_events + user_events
                
                if all_events:
                    # --- 新增：区分节日和提醒 ---
                    greetings = []  # 当天的节日
                    reminders = []  # 对未来日子的提醒

                    for event in all_events:
                        event_name = event['name']
                        if event.get('event_type') == 'greeting':
                            greetings.append(event_name)
                        elif event.get('event_type') == 'reminder':
                            reminders.append(event_name)
                        else:
                            # 兼容旧的或未分类的事件，默认视为节日
                            greetings.append(event_name)
                    
                    # --- 优化拼接逻辑 ---
                    festival_parts = []
                    if greetings:
                        unique_greetings = list(dict.fromkeys(greetings))
                        festival_parts.append(f"今天是{', '.join(unique_greetings)}")
                    if reminders:
                        unique_reminders = list(dict.fromkeys(reminders))
                        festival_parts.append(f"提醒：{', '.join(unique_reminders)}")

                    if festival_parts:
                        festival_info = "，" + "；".join(festival_parts)
                    else:
                        festival_info = ""
                else:
                    festival_info = ""
            except Exception as e:
                logging.warning(f"获取节日信息失败: {e}")
                festival_info = ""
            
            # 获取节气信息（lunar-python内置）
            jieqi = lunar_today.getJieQi()
            jieqi_info = f"，今日节气：{jieqi}" if jieqi else ""
            
            # 组合所有信息，采用更自然的表达方式
            base_time = f"{solar_str} {weekday_str}，北京时间{time_period}{time_str}"
            time_parts = [base_time, lunar_str, festival_info.strip('，')]
            
            # 节气信息的自然表达
            if jieqi_info:
                jieqi_desc = jieqi_info.strip('，').replace("今日节气：", "")
                time_parts.append(f"今日节气为{jieqi_desc}")
            
            # 过滤空字符串并用逗号连接
            return "，".join(filter(None, time_parts))
            
        except Exception as e:
            logging.warning(f"获取中文时间信息失败，使用默认格式: {e}")
            now = dt.datetime.now()
            weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
            weekday_str = weekdays[now.weekday()]
            return now.strftime(f"现在是北京时间%Y年%m月%d日 %H时%M分%S秒，{weekday_str}，农历信息获取失败")

    def _update_system_prompt(self, user_id: str, context_placeholders: dict = None):
        """
        统一的动态上下文注入器（不仅仅是时间）
        
        Args:
            user_id: 用户ID
            context_placeholders: 需要替换的占位符字典，如 {"current_time": "2025-10-14 18:30:00"}
        """
        try:
            # 确保会话存在且不为空
            if not self.sessions.get(user_id) or not self.sessions[user_id][0]['role'] == 'system':
                logging.warning(f"无法为用户 {user_id} 更新系统提示词：未找到有效的系统消息。")
                return

            original_system_prompt = self.sessions[user_id][0]['content']

            # --- 在会话开始时注入初始角色状态 ---
            # 检查是否已存在记忆摘要
            has_summary = "--- 对话记忆摘要 ---" in original_system_prompt

            # 如果没有摘要，说明是新会话或刚重置，尝试注入初始状态
            if not has_summary:
                user_persona_name = self.persona_manager.get_user_persona(user_id)
                user_persona = PERSONAS.get(user_persona_name, {})
                dynamic_attributes = user_persona.get("dynamic_attributes")

                if dynamic_attributes:
                    initial_attributes_text = []
                    for attr_name, attr_config in dynamic_attributes.items():
                        initial_value = attr_config.get("initial_value", 0)
                        initial_attributes_text.append(f"- {attr_name}: {initial_value}")
                    
                    initial_attributes_section = "\n".join(initial_attributes_text)
                    
                    # 构建初始状态块
                    initial_state_prompt = f"""
--- 对话记忆摘要 ---
```
--- 角色状态 ---
{initial_attributes_section}
```
"""
                    # 将初始状态注入到原始角色设定的末尾
                    original_system_prompt += initial_state_prompt
                    logging.info(f"为用户 {user_id} 的新会话注入了初始角色状态。")

            # 1. 注入当前时间（使用中文格式）
            current_time_str = self._get_chinese_time_info(user_id)
            time_prompt = f"\n\n# 当前时间\n- {current_time_str}"
            # 使用正则表达式移除之前可能注入的时间信息，防止重复
            cleaned_prompt = re.sub(r'\n\n# (Current Time|当前时间)\n-.*', '', original_system_prompt, flags=re.DOTALL)
            
            # 注入新的时间信息
            updated_prompt = cleaned_prompt + time_prompt

            # 动态对话示例注入
            if self.dialogue_engine:
                try:
                    # 【修复】在注入新的对话示例前，先移除旧的，防止重复累积
                    updated_prompt = re.sub(r'\n\n--- 动态对话示例.*?---.*', '', updated_prompt, flags=re.DOTALL)
                    updated_prompt = updated_prompt.rstrip() # 移除可能产生的尾部空白

                    user_persona_name = self.persona_manager.get_user_persona(user_id)

                    # 从记忆摘要中提取当前角色状态
                    current_attributes = self._extract_current_attributes(updated_prompt, user_persona_name)

                    # 传递状态参数给动态对话引擎
                    enhanced_prompt = self.dialogue_engine.inject_dialogue_to_prompt(
                        updated_prompt,
                        user_persona_name,
                        current_attributes
                    )

                    if enhanced_prompt != updated_prompt:
                        updated_prompt = enhanced_prompt
                        logging.info(f"为用户 {user_id} 注入了动态对话示例，当前状态: {current_attributes}")
                except Exception as e:
                    logging.warning(f"为用户 {user_id} 注入动态对话示例失败: {e}")
                    # 注入失败时继续使用原提示词

            # 存储上下文信息供后续替换使用
            if context_placeholders is None:
                context_placeholders = {}
            context_placeholders.update({"current_time": current_time_str})

            # 将更新后的提示词和上下文信息都存储起来
            self.sessions[user_id][0]['content'] = updated_prompt
            self._context_info[user_id] = context_placeholders  # 新增存储

            logging.info(f"已为用户 {user_id} 的系统提示词成功注入当前时间: {current_time_str}")

        except Exception as e:
            logging.error(f"为用户 {user_id} 动态更新系统提示词失败: {e}")

    async def get_response(self, user_id: str, message: str, is_proactive_task: bool = False) -> str:
        """
        异步获取OpenAI的回复，并在需要时管理记忆。
        此版本包含自动API切换功能。
        """
        # 输入验证
        if not message or not message.strip():
            return "我说，你到底有没有在输入内容？我可没时间陪你玩这种无聊的测试。"

        if len(message) > 4000:  # 防止过长的消息
            return "你的信息太长了，简直就像一篇学术垃圾。简练一点，说重点！"

        self.user_activity[user_id] = time.time()

        # --- 会话加载逻辑 ---
        # 1. 确定当前角色
        user_persona_name = self.persona_manager.get_user_persona(user_id)

        # 2. 检查内存中的会话是否与当前角色匹配
        # 如果用户切换了角色，或者内存中没有会话，都需要重新加载
        if self.session_personas.get(user_id) != user_persona_name:
            logging.info(f"用户 {user_id} 角色已从 '{self.session_personas.get(user_id)}' 切换到 '{user_persona_name}'，或内存中无会话。正在加载新会话...")
            
            # 清理旧的内存会话（如果存在）
            if user_id in self.sessions:
                del self.sessions[user_id]
            if user_id in self.initial_system_prompts:
                del self.initial_system_prompts[user_id]

            # 3. 尝试从数据库加载新角色的会话
            loaded_session = self.persistence_manager.load_session(user_id, user_persona_name)
            
            if loaded_session:
                # 数据库命中，加载会话
                self.sessions[user_id] = loaded_session
                # 确保 initial_system_prompts 也被恢复
                if loaded_session and loaded_session[0]['role'] == 'system':
                    self.initial_system_prompts[user_id] = loaded_session[0]['content']
            else:
                # 4. 数据库未命中，为新角色初始化全新会话
                logging.info(f"为用户 {user_id} 初始化新会话，使用角色: {user_persona_name}")
                if user_persona_name not in PERSONAS:
                    logging.warning(f"用户 {user_id} 的角色 '{user_persona_name}' 不存在，使用默认角色")
                    user_persona_name = ACTIVE_PERSONA_NAME
                user_persona = PERSONAS[user_persona_name]
                self.sessions[user_id].append({"role": "system", "content": user_persona["prompt"]})
                self.initial_system_prompts[user_id] = user_persona["prompt"]
            
            # 5. 更新内存会话的角色标记
            self.session_personas[user_id] = user_persona_name

        # --- 会话加载逻辑结束 ---
        
        # 根据是否为主动任务，决定如何处理会话历史
        if is_proactive_task:
            # 对于主动任务，我们将任务prompt作为“内部思考”注入，但不希望它被总结
            # 所以我们先进行可能的记忆总结，然后再添加本次任务的prompt
            logging.info(f"为用户 {user_id} 执行主动任务，先进行记忆检查...")
        else:
            # 对于用户的正常消息，直接添加
            self.sessions[user_id].append({"role": "user", "content": message, "timestamp": time.time()})


        # --- 动态注入当前时间到系统提示词 ---
        # 对于主动任务，在记忆管理后，再将任务prompt添加到会话末尾
        if is_proactive_task:
            # 模拟一个系统指令，让LLM知道这是一个需要它主动发起的话题
            proactive_prompt = f"[系统指令：这是一个由你主动发起的会话。请结合我们的对话历史，自然地开启一个话题。要求：{message}]"
            self.sessions[user_id].append({"role": "user", "content": proactive_prompt, "timestamp": time.time()})
            logging.info(f"已为用户 {user_id} 的主动任务注入上下文感知prompt。")

        # 在请求AI回复之前，检查并管理记忆（对两种情况都适用）
        try:
            await self._manage_memory(user_id)
        except Exception as e:
            logging.error(f"内存管理出错: {e}")
            # 内存管理失败时，继续尝试回复，但记录错误
        
        # 【核心修正】统一的动态上下文注入和占位符替换
        # 1. 更新系统提示词，并获取所有动态上下文信息
        context_placeholders = {}
        self._update_system_prompt(user_id, context_placeholders)

        # 2. 替换会话历史中最后一条用户消息的占位符
        # 这样可以同时处理普通消息和主动任务消息
        if self.sessions[user_id] and self.sessions[user_id][-1]['role'] == 'user':
            last_message_content = self.sessions[user_id][-1]['content']
            for placeholder, value in context_placeholders.items():
                if f"{{{placeholder}}}" in last_message_content:
                    last_message_content = last_message_content.replace(f"{{{placeholder}}}", str(value))
                    logging.info(f"为用户 {user_id} 替换占位符 {{{placeholder}}} -&gt; {value}")
            self.sessions[user_id][-1]['content'] = last_message_content
        
        # --- 【核心修改】重构API切换逻辑 ---
        assistant_reply = None
        api_call_successful = False  # API调用成功标志

        # 1. 检查是否有手动指定的API，并将其作为首选
        manually_switched_api_name = self.api_manager.current_api_name
        all_apis = self.api_manager.get_all_available_apis_sorted()
        
        available_apis = []
        if manually_switched_api_name:
            # 找到手动切换的API配置
            switched_api_config = next((api for api in all_apis if api.get('name') == manually_switched_api_name), None)
            if switched_api_config:
                # 将手动切换的API放在列表首位
                available_apis.append(switched_api_config)
                # 添加其他API作为备选（排除已添加的）
                available_apis.extend([api for api in all_apis if api.get('name') != manually_switched_api_name])
                logging.info(f"检测到手动切换的API '{manually_switched_api_name}'，将优先尝试。")

        if not available_apis:
            # 如果没有手动切换或找不到，则使用原始的排序列表
            available_apis = all_apis

        if not available_apis:
            logging.error("没有可用的API进行尝试。")
            return "哼，看起来所有机关的线路都出问题了。服务暂时不可用，你待会再试试吧，笨蛋。"

        # 2. 遍历这个列表，而不是一个固定的数字范围
        for attempt, api_config in enumerate(available_apis):
            current_api_name = api_config.get('name')
            logging.info(f"正在尝试API: {current_api_name} (第 {attempt + 1}/{len(available_apis)} 个可用API)")

            try:
                # 3. 为本次尝试动态创建客户端
                temp_client = AsyncOpenAI(
                    api_key=api_config["api_key"],
                    base_url=api_config["base_url"]
                )

                model = api_config.get("model", "gpt-3.5-turbo")

                # 调用OpenAI API获取回复
                response = await temp_client.chat.completions.create(
                    model=model,
                    messages=self.sessions[user_id],
                    timeout=60.0  # 设置超时时间
                )
                assistant_reply = response.choices[0].message.content

                 # 检查回复内容是否有效，如果为空或仅包含空白，则视作失败并尝试下一个API
                if not assistant_reply or not assistant_reply.strip():
                    logging.warning(f"API {current_api_name} 返回了空内容，可能已被内容审查过滤。将视作调用失败并尝试下一个API。")
                    self.api_manager.record_api_call(False, current_api_name) # 显式记录失败
                    assistant_reply = None  # 确保在循环结束后此值为空
                    continue  # 立即结束本次循环，直接开始下一次循环（尝试下一个API）

                # 4. 只有在内容有效时，才算成功，记录成功，标记状态，并跳出循环
                self.api_manager.record_api_call(True, current_api_name)
                logging.info(f"API {current_api_name} 调用成功。")
                api_call_successful = True  # 标记API调用成功
                break

            except (APIError, RateLimitError, Exception) as e:
                # 5. 失败后，记录失败，然后循环会自动进入下一个API
                logging.error(f"API {current_api_name} 调用失败，将尝试下一个: {e}")
                self.api_manager.record_api_call(False, current_api_name)
                assistant_reply = None # 确保异常后 assistant_reply 为 None
                continue
        
        # 如果所有API尝试（包括返回空内容的）都失败了
        if not api_call_successful:
            assistant_reply = "哼，所有线路都出问题了呢，你待会再试试吧，笨蛋。"

        # 在存入历史记录之前，先剥离思考过程，只保留干净的回复内容
        # 这样可以防止记忆总结时把思考过程也总结进去
        has_reasoning, _, clean_reply = self.reasoning_manager.detect_reasoning(assistant_reply)
        
        # 如果剥离后内容为空，说明模型可能只生成了思考内容，这通常是错误的
        if has_reasoning and not clean_reply.strip():
            logging.warning(f"模型回复只包含思考内容，没有有效回复。原始回复: {assistant_reply[:200]}")
            # 在这种情况下，我们保留原始回复，以便调试，但通常这表示需要调整prompt
            content_to_save = assistant_reply
        else:
            content_to_save = clean_reply

        # 只有在API调用成功时，才将助手的回复添加到会话中
        if api_call_successful:
             self.sessions[user_id].append({"role": "assistant", "content": content_to_save, "timestamp": time.time()})

        # --- 保存会话到数据库 ---
        if self.sessions[user_id]:
            current_persona = self.persona_manager.get_user_persona(user_id)
            self.persistence_manager.save_session(user_id, current_persona, self.sessions[user_id])

        # 处理推理内容显示
        # 获取用户的推理显示偏好
        show_reasoning = self.preference_manager.get_user_preference(user_id)

        # 记录推理统计信息用于调试
        reasoning_stats = self.reasoning_manager.extract_reasoning_stats(assistant_reply)
        if reasoning_stats["has_reasoning"]:
            logging.debug(f"用户 {user_id} 收到推理回复: 推理长度={reasoning_stats['reasoning_length']}, 回复长度={reasoning_stats['response_length']}")

        # 根据用户偏好格式化回复
        formatted_reply = self.reasoning_manager.format_response(assistant_reply, show_reasoning)

        # 添加调试日志
        current_msg_count = len(self.sessions[user_id])
        api_info = self.api_manager.get_current_api_info()
        logging.debug(f"用户 {user_id} 当前会话消息数量: {current_msg_count}/{self.summary_trigger_count + 1}, 使用API: {api_info.get('name', 'unknown')}")

        return formatted_reply
    async def _manage_memory(self, user_id: str):
        """
        管理用户的对话记忆。如果对话长度超过阈值，则进行总结。
        """
        session = self.sessions[user_id]
        # +1 是因为system prompt占了一个位置
        if len(session) < self.summary_trigger_count + 1:
            return  # 对话还不够长，无需总结

        logging.info(f"用户 {user_id} 的对话已达到 {SESSION_SUMMARY_TRIGGER_ROUNDS} 轮，开始进行记忆总结...")

        # 1. 提取需要保留和需要总结的部分
        # 需要保留的最近消息数量
        messages_to_keep_count = ROUNDS_TO_KEEP_AFTER_SUMMARY * 2

        # 提取最近的对话（用户+助手）
        recent_history = session[-messages_to_keep_count:]
        # 提取需要被总结的旧对话（排除system prompt和最近对话）
        history_to_summarize = session[1:-messages_to_keep_count]

        if not history_to_summarize:
            logging.info("没有需要总结的旧对话，跳过。")
            return

        # 2. 调用AI进行总结（现在会抛出异常如果失败）
        try:
            summary = await self._summarize_conversation(history_to_summarize, user_id)
            
            # 3. 构建新的会话历史
            # 从 self.initial_system_prompts 缓存中获取基底。
            # 这是本方案成功的关键。这个缓存是一个“纯净”的快照，
            # 它只包含原始角色设定和上一次总结保存的摘要，
            # 而没有被 _update_system_prompt 方法注入的、临时的动态内容（如时间、示例）。
            # 这为我们提供了一个稳定、可预测的操作对象。
            base_prompt_with_old_summary = self.initial_system_prompts.get(user_id, "")
            # 使用正则表达式，安全地移除基底中可能存在的旧摘要。
            base_prompt = re.sub(r'\n\n--- 对话记忆摘要 ---.*', '', base_prompt_with_old_summary, flags=re.DOTALL).strip()

            # 将 LLM 生成的全新、完整的摘要附加到干净的基底后面
            new_system_prompt = f"{base_prompt}\n\n--- 对话记忆摘要 ---\n{summary}"

            # 创建新的会话列表
            new_session = [{"role": "system", "content": new_system_prompt}]
            new_session.extend(recent_history)  # 将保留的最近对话追加回来

            # 替换掉旧的会话历史
            self.sessions[user_id] = new_session

            # 【重要】不要再用包含摘要的 new_system_prompt 来污染 initial_system_prompts 缓存。
            # self.initial_system_prompts 应该只在会话初次加载时设置一次。
            # 因此，删除下面这行代码：
            # self.initial_system_prompts[user_id] = new_system_prompt 

            logging.info(f"用户 {user_id} 的记忆总结完成。")

            # 调试日志：记录新会话的结构
            logging.debug(f"用户 {user_id} 新会话结构 - 消息数量: {len(new_session)}, 系统提示长度: {len(new_system_prompt)}")
            if "--- 对话记忆摘要 ---" in new_system_prompt:
                logging.debug(f"用户 {user_id} 记忆摘要已注入到系统提示中")
            else:
                logging.warning(f"用户 {user_id} 记忆摘要未找到在系统提示中")

        except MemorySummaryError as e:
            # 总结失败：不更新系统提示词，保持原有状态
            logging.warning(f"用户 {user_id} 的记忆总结失败，跳过本次总结: {e}")
            # 不更新会话，保持原有的系统提示词
            return

    async def _summarize_conversation(self, history: List[Dict[str, str]], user_id: str) -> str:
        """
        使用OpenAI API来总结一段对话历史。
        支持多API自动切换机制。

        Args:
            history: 需要被总结的对话消息列表。
            user_id: 用户ID，用于获取角色配置

        Returns:
            返回总结后的文本。

        Raises:
            MemorySummaryError: 当所有API都失败时抛出
        """
        # --- 将对话历史格式化为带时间戳的纯文本 ---
        transcript_parts = []
        for msg in history:
            # 检查消息是否包含时间戳
            if 'timestamp' in msg:
                # 将时间戳转换为可读格式
                msg_time_str = dt.datetime.fromtimestamp(msg['timestamp']).strftime('%Y-%m-%d %H:%M')
                transcript_parts.append(f"[{msg_time_str}] {msg['role']}: {msg['content']}")
            else:
                # 对于没有时间戳的旧消息（兼容性处理）
                transcript_parts.append(f"{msg['role']}: {msg['content']}")
        transcript = "\n".join(transcript_parts)

        # 使用统一的时间源，从系统提示词获取
        summary_time = self._context_info.get(user_id, {}).get("current_time", dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
        today = dt.datetime.now().strftime("%Y-%m-%d")

        # --- 动态生成记忆摘要提示词，基于用户的角色 ---
        # 获取用户对应的角色配置
        user_persona_name = self.persona_manager.get_user_persona(user_id)

        # 添加调试日志，记录角色获取过程
        logging.info(f"为用户 {user_id} 生成记忆摘要，获取角色偏好: {user_persona_name}")

        # 验证角色是否存在
        if user_persona_name not in PERSONAS:
            logging.warning(f"用户 {user_id} 的角色 '{user_persona_name}' 不存在，使用默认角色")
            user_persona_name = ACTIVE_PERSONA_NAME

        user_persona = PERSONAS[user_persona_name]
        memory_template = user_persona.get("memory_summary_template", {})
        dynamic_attributes = user_persona.get("dynamic_attributes", {}) # 获取动态属性配置

        # 如果没有配置记忆摘要模板，使用通用模板
        if not memory_template:
            # 通用模板（向后兼容）
            role_name = user_persona.get("metadata", {}).get("assistant_name", "助手")
            user_name = user_persona.get("metadata", {}).get("user_name", "用户")
            role_desc = "AI助手"
            research_style = "备忘录"
            examples = ["用户今天很开心", "我们讨论了有趣的话题", "我帮助解决了问题"]
        else:
            # 使用角色配置的模板
            role_name = memory_template.get("role_name", "助手")
            user_name = memory_template.get("user_name", "用户")
            role_desc = memory_template.get("role_description", "AI助手")
            research_style = memory_template.get("research_notes_style", "备忘录")
            examples = memory_template.get("examples", ["用户今天很开心"])

        # 构建动态提示词
        examples_text = "\n".join([f"- {example}" for example in examples])

        # --- 【公共操作】从旧的摘要中提取上一次的状态 ---
        # 注意：这里的 session[0] 是旧的、总结前的 system prompt
        old_summary_match = re.search(
            r"--- 对话记忆摘要 ---\n(.*?)(?=\n\n#|\n\n---|$)", self.sessions[user_id][0]['content'], re.DOTALL
        )
        # group(1) 捕获的是摘要内容
        old_summary = old_summary_match.group(1).strip() if old_summary_match else ""

        # --- 根据是否存在动态属性，构建不同的System Prompt ---
        if dynamic_attributes:
            # --- 构建包含动态属性更新逻辑的复杂Prompt ---

            # 1. 构建属性更新规则的文本
            attributes_rules_text = []
            initial_attributes_text = []
            for attr_name, attr_config in dynamic_attributes.items():
                attributes_rules_text.append(f"#### {attr_name}\n- **描述**: {attr_config['description']}\n- **更新规则**:\n{attr_config['update_rules']}")
                initial_attributes_text.append(f"- {attr_name}: {attr_config['initial_value']}")

            attributes_rules_section = "\n".join(attributes_rules_text)
            initial_attributes_section = "\n".join(initial_attributes_text)

            system_prompt_content = f"""# 指令：作为角色的客观心智分析师，对记忆摘要与角色状态进行增量更新

## 核心原则 (绝对遵守)
1.  **客观中立的属性评估**: 你的首要任务是**作为一名中立的第三方分析师**，冷静、客观地评估属性变化。**默认值为“无变化”**。只有当【新的对话记录】中出现了**明确的、强有力的证据**，完全符合【属性更新规则】时，才允许对属性数值进行调整。**严禁代入角色进行感性判断。**
2.  **记忆保留优先**: 你的次要任务是保留所有有价值的记忆。严禁无故删除或修改【旧的记忆摘要】中的任何条目。所有旧记忆都必须被继承。
3.  **增量更新模式**: 将你的任务视为在【旧的记忆摘要】基础上进行“打补丁”式的增量更新，而不是完全重写。
4.  **逻辑一致性**: 所有的记忆流动和属性变化都必须有明确的、可追溯的原因，这些原因源自【新的对话记录】。

## 分析对象
你的分析对象是 **{role_name}**，一名{role_desc}。**你的任务是站在旁观者的角度，冷静分析她的内心变化，而不是扮演她。**

## 任务
现在是 **{summary_time}**，你需要严格按照以下工作流程，将【新的对话记录】中的信息整合进【旧的记忆摘要】，并更新角色状态。

## 工作流程 (必须严格遵守)

### 步骤1：继承
- **完整继承**：首先，将【旧的记忆摘要】的全部内容（包括角色状态和三层记忆）作为新摘要的基础。

### 步骤2：分析新对话
- 阅读【新的对话记录】，识别出新增信息、情感变化、重要约定，以及与旧记忆相关联的话题。

### 步骤3：评估属性变化 (关键步骤)
- **A. 审慎评估**: 以**“默认无变化”**为前提，逐一检查每个属性。
- **B. 寻找正向证据**: 对照【属性更新规则】，在【新的对话记录】中寻找**确凿的**、能触发属性**增加**的言语或行为。例如，用户是否真的“表达了关心”？还是只是一句客套？
- **C. 寻找负向证据**: **必须主动地**对照【属性更新规则】，在【新的对话记录】中寻找可能触发属性**降低**的言语或行为。例如，用户是否“表现出冷淡”或“忽略了角色”？
- **D. 综合判断**:
    - 如果只有正向证据，则适当增加数值。
    - 如果只有负向证据，则**必须降低**数值。
    - 如果同时存在或证据不明显（如日常寒暄），则**维持数值不变**。
    - **撰写原因**: 在状态面板中，用**客观的分析师口吻**，简短、精确地描述数值变化的**直接原因**。例如：“原因: 用户在对话中表现冷淡，触发好感度降低规则。”而不是“原因: 他不理我，我好难过。”

### 步骤4：更新记忆条目
- **对于新信息**: 在【短期记忆】中创建新条目，并添加初始标签，比如： `[首次: {today} | 最近: {today} | 次数: 1]`。
- **对于旧信息**: 在继承的旧条目上，更新其标签中的“最近”日期和“次数”(+1)，**不要改写记忆描述本身，除非是为了修正错误或补充关键细节**。

### 步骤5：执行记忆流动
- **晋升**: 检查所有记忆条目，如果满足【晋升规则】，则将其移动到更高的层级。
- **遗忘**: 审慎地检查【短期记忆】，只有严格满足【遗忘规则】的条目才能被删除。

### 步骤6：生成新摘要
- 整合以上所有变更，输出最终的、结构化的记忆摘要。
- 在输出前进行自我检查：“对比旧摘要，我是否无故遗漏了任何条目？我的属性更新是否有明确的对话证据支持？”

## 记忆晋升规则
- 累计提及次数 ≥ 4次：【短期记忆】→【长期记忆】
- 累计提及次数 ≥ 8次：【长期记忆】→【核心档案】
- **特殊通道**: 包含重大承诺、深刻情感转折或关键个人信息的记忆，应被立即提升至【长期记忆】或【核心档案】。

## 记忆遗忘规则 (必须严格满足所有条件)
只有**同时满足**以下所有条件的【短期记忆】条目才能被删除：
1.  **位置**: 必须位于【短期记忆】层级。
2.  **时间**: 超过7天未被再次提及。
3.  **频率**: 历史总提及次数 ≤ 3次。
4.  **重要性**: 内容是客观琐事，不包含承诺、约定或用户的个人偏好。
- **安全原则**: 如果不确定，选择保留。

## 初始状态 (仅在旧摘要中无状态时使用)
```
--- 角色状态 ---
{initial_attributes_section}
```

## 属性更新规则
{attributes_rules_section}
**注意：每个属性值都不能大于描述中的规定范围。**

## 输出格式要求

### 角色状态面板格式
```
--- 角色状态 ---
- <属性状态名称1>: <当前数值> [上次: <上次数值>, 原因: <简短、客观的分析>]
- <属性状态名称2>: <当前数值> [上次: <上次数值>, 原因: <简短、客观的分析>]
- <属性状态名称3>: <当前数值> [上次: <上次数值>, 原因: <简短、客观的分析>]
```

### 三层记忆结构示例
```
### 核心档案 (稳定且高价值的关键信息，只更新、增加，不能删除)
* **<分类标题1>**:
  - <具体记忆描述1>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
  - <具体记忆描述2>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
* **<分类标题2>**:
  - <具体记忆描述3>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]

### 长期记忆 (持续性话题与计划，可更新、增加，谨慎删除)
* **<分类标题3>**:
  - <具体记忆描述4>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
* **<分类标题4>**:
  - <具体记忆描述5>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]

### 短期记忆 (近期发生的事件，临时信息，可更新、增加、删除)
* **<分类标题5>**:
  - <具体记忆描述6>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
  - <具体记忆描述7>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
```

## 摘要总体要求

1. **双重口吻 (重要！)**:
   - **记忆摘要的描述部分**: 必须用我（{role_name}）的第一人称视角，就像在整理自己的{research_style}。这部分是**主观的、角色扮演的**。
   - **角色状态面板中的[原因]部分**: 必须是**客观、中立的分析师口吻**，用来说明数值变化的原因。这部分是**绝对客观的**。
2. **结构严谨**: 严格按照角色状态+三层记忆的结构。
3. **标签完整**: 确保每条记忆都有格式正确的记忆标签。
4. **内容详实**: 在**不超过 {MAX_SUMMARY_LENGTH} 个字符**的前提下，尽可能多地包含有价值的信息。

## 示例风格
{examples_text}

## 注意事项
- 状态变化原因要简洁明了，基于对话证据，不超过20字。
- 记忆描述要体现情感色彩和关系进展。
- 删除的条目必须**严格**满足【遗忘规则】。

---
直接输出摘要内容，从角色状态面板开始，不要添加任何额外解释，输出预计为长文。"""
            user_prompt_content = f"这是旧的记忆摘要：\n```\n{old_summary}\n```\n\n这是需要整理的新的对话记录：\n```\n{transcript}\n```\n\n请开始整理，把包含最新角色状态的新摘要直接给我："

        else:
            # --- 使用不包含动态属性的优化Prompt ---
            system_prompt_content = f"""# 指令：作为角色心智模型，对记忆摘要进行增量更新

## 核心原则 (绝对遵守)
1.  **记忆保留优先**: 你的首要任务是**保留**所有有价值的记忆。**严禁无故删除或修改【旧的记忆摘要】中的任何条目**。所有旧记忆都必须被继承到新摘要中，除非它们明确满足下面的【遗忘规则】。
2.  **增量更新模式**: 将你的任务视为在【旧的记忆摘要】基础上进行**“打补丁”式的增量更新**，而不是完全重写。你是在编辑和完善，不是在创作。
3.  **逻辑一致性**: 所有的记忆层级变动都必须有明确的、可追溯的原因，这些原因源自【新的对话记录】。

## 角色
你就是{role_name}，一名{role_desc}。

## 任务
现在是 **{summary_time}**，你需要严格按照以下工作流程，将【新的对话记录】中的信息整合进【旧的记忆摘要】，生成一份更新后的记忆摘要。

## 工作流程 (必须严格遵守)

### 步骤1：继承
- **完整继承**：首先，将【旧的记忆摘要】的全部内容作为新摘要的基础。

### 步骤2：分析新对话
- 阅读【新的对话记录】，识别出新增信息、情感变化、重要约定，以及与旧记忆相关联的话题。

### 步骤3：更新
- **对于新信息**: 在【短期记忆】中创建新条目，并添加初始标签，比如： `[首次: {today} | 最近: {today} | 次数: 1]`。
- **对于旧信息**: 在继承的旧条目上，直接更新其标签中的“最近”日期和“次数”(+1)。**不要改写记忆描述本身，除非是为了修正错误或补充关键细节**。

### 步骤4：记忆流动 (晋升与遗忘)
- **晋升**: 检查所有记忆条目，如果满足【晋升规则】，则将其从当前层级**移动**到更高的层级。
- **遗忘**: 审慎地检查【短期记忆】，只有**严格满足**【遗忘规则】的条目才能被删除。

### 步骤5：生成新摘要
- 整合以上所有变更，输出最终的、结构化的记忆摘要。
- 在输出前进行自我检查：**“对比旧摘要，我是否无故遗漏了任何条目？”**

## 记忆晋升规则
- 累计提及次数 ≥ 4次：【短期记忆】→【长期记忆】
- 累计提及次数 ≥ 8次：【长期记忆】→【核心档案】
- **特殊通道**: 包含重大承诺、深刻情感转折或关键个人信息（如生日、纪念日、兴趣爱好等）的记忆，无论次数如何，都应被立即提升至【长期记忆】或【核心档案】。

## 记忆遗忘规则 (必须严格满足所有条件)
只有**同时满足**以下所有条件的【短期记忆】条目才能被删除：
1.  **位置**: 必须位于【短期记忆】层级。
2.  **时间**: 超过7天未被再次提及。
3.  **频率**: 历史总提及次数 ≤ 3次。
4.  **重要性**: 内容本身是客观的、非情感化的琐事，且不包含任何承诺、约定或用户的个人偏好。
- **安全原则**: **如果不确定一条记忆是否应该被遗忘，选择保留它。**

## 输出格式要求

### 三层记忆结构示例
```
### 核心档案 (稳定且高价值的关键信息，只更新、增加，不能删除)
* **<分类标题1>**:
  - <具体记忆描述1>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
  - <具体记忆描述2>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
* **<分类标题2>**:
  - <具体记忆描述3>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]

### 长期记忆 (持续性话题与计划，可更新、增加，谨慎删除)
* **<分类标题3>**:
  - <具体记忆描述4>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
* **<分类标题4>**:
  - <具体记忆描述5>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]

### 短期记忆 (近期发生的事件，临时信息，可更新、增加、删除)
* **<分类标题5>**:
  - <具体记忆描述6>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
  - <具体记忆描述7>。[首次: YYYY-MM-DD | 最近: YYYY-MM-DD | 次数: N]
```

## 摘要总体要求

1. **角色口吻**: 必须用我（{role_name}）的第一人称视角，就像在整理自己的{research_style}。描述要生动、符合人设，避免干巴巴的事实罗列。
2. **结构严谨**: 严格按照三层记忆的结构，层级清晰。
3. **标签完整**: 重要信息都要有记忆标签，日期格式统一为YYYY-MM-DD。
4. **内容详实**: 在**不超过 {MAX_SUMMARY_LENGTH} 个字符**的前提下，尽可能多地包含有价值的信息。
5. **容错处理**: 如果格式有误，优先保证信息完整性，其次是格式正确。

## 示例风格
{examples_text}

## 注意事项
- 状态变化原因要简洁明了，不超过20字
- 记忆描述要体现情感色彩和关系进展
- 避免重复记录相同内容，通过提及次数体现重要性
- 删除的条目必须**严格**满足【遗忘规则】，否则请勿删除

---
直接输出摘要内容，按照三层记忆结构，不要添加任何额外解释，输出预计为长文。"""
            user_prompt_content = f"这是旧的记忆摘要：\n```\n{old_summary}\n```\n\n这是需要整理的新的对话记录：\n```\n{transcript}\n```\n\n请开始整理，把结构化的新摘要直接给我："

        summarization_messages = [
            {
                "role": "system",
                "content": system_prompt_content
            },
            {
                "role": "user",
                "content": user_prompt_content
            }
        ]

        # --- 【核心修复】使用API切换机制而不是固定客户端 ---
        # 获取所有可用API，按权重排序
        available_apis = self.api_manager.get_all_available_apis_sorted()
        if not available_apis:
            raise MemorySummaryError("没有可用的API进行记忆总结")

        # 遍历所有可用API，尝试进行总结
        for api_config in available_apis:
            api_name = api_config["name"]
            try:
                # 创建临时客户端
                temp_client = AsyncOpenAI(
                    api_key=api_config["api_key"],
                    base_url=api_config["base_url"]
                )

                # 调用API
                response = await temp_client.chat.completions.create(
                    model=api_config.get("model", "gpt-3.5-turbo"),
                    messages=summarization_messages,
                    temperature=0.3,  # 使用较低的温度让总结更具事实性
                )

                summary = response.choices[0].message.content

                # 成功：记录成功并返回
                self.api_manager.record_api_call(True, api_name)
                logging.info(f"记忆总结成功，使用API: {api_name}")

                # 清理推理内容
                _, _, clean_summary = self.reasoning_manager.detect_reasoning(summary)
                return clean_summary.strip()

            except Exception as e:
                # 失败：记录失败，继续下一个API
                logging.warning(f"API {api_name} 记忆总结失败: {e}")
                self.api_manager.record_api_call(False, api_name)
                continue

        # 所有API都失败了
        raise MemorySummaryError(f"所有可用API都失败，无法进行记忆总结。失败的API: {[api['name'] for api in available_apis]}")

    def get_memory_summary(self, user_id: str) -> str:
        """获取指定用户的当前记忆摘要。"""
        logging.debug(f"开始获取用户 {user_id} 的记忆摘要")

        if user_id not in self.sessions or not self.sessions[user_id]:
            logging.debug(f"用户 {user_id} 没有会话记录")
            return "当前没有您的会话记忆。"

        system_prompt = self.sessions[user_id][0]['content']
        logging.debug(f"用户 {user_id} 系统提示词长度: {len(system_prompt)} 字符")

        # 匹配从 "--- 对话记忆摘要 ---" 开始，直到 "# 当前时间" 之前的所有内容
        match = re.search(
            r"(---\s*对话记忆摘要\s*---.*?)(?=\n\n# 当前时间|$)", system_prompt, re.DOTALL
        )

        if match:
            # 提取完整的记忆摘要内容
            full_summary_block = match.group(1).strip()
            logging.debug(f"用户 {user_id} 找到记忆摘要，长度: {len(full_summary_block)} 字符")

            # 获取用户角色配置以生成个性化标题
            user_persona_name = self.persona_manager.get_user_persona(user_id)
            user_persona = PERSONAS[user_persona_name]
            memory_template = user_persona.get("memory_summary_template", {})
            research_style = memory_template.get("research_notes_style", "研究笔记")
            assistant_name = user_persona.get("metadata", {}).get("assistant_name", "助手")

            # 格式化最终输出，将 "对话记忆摘要" 替换为角色定义的样式
            final_summary = full_summary_block.replace("对话记忆摘要", research_style, 1)
            logging.debug(f"用户 {user_id} 记忆摘要格式化完成，返回长度: {len(final_summary)} 字符")
            return f"{assistant_name}的{research_style}：\n{final_summary}"
        else:
            logging.debug(f"用户 {user_id} 未找到记忆摘要标记")
            # 根据用户角色返回不同的默认消息
            user_persona_name = self.persona_manager.get_user_persona(user_id)
            user_persona = PERSONAS[user_persona_name]
            memory_template = user_persona.get("memory_summary_template", {})

            if memory_template:
                role_name = memory_template.get("role_name", "助手")
                return f"{role_name}：目前还没有值得记录的数据。等我们的对话更有价值一些再说吧。"
            else:
                return "哼，目前还没有值得记录的数据。等我们的对话更有价值一些再说吧。"
    
    def reset_session(self, user_id: str):
        """
        重置指定用户的会话。
        """
        # --- 增加数据库删除操作 ---
        # 在删除内存会话前，先获取当前角色，以便删除正确的数据库记录
        current_persona = self.persona_manager.get_user_persona(user_id)
        
        if user_id in self.sessions:
            del self.sessions[user_id]
        if user_id in self.user_activity:
            del self.user_activity[user_id]
        if user_id in self.initial_system_prompts:
            del self.initial_system_prompts[user_id]
        if user_id in self.session_personas:
            del self.session_personas[user_id]

        # 从数据库中删除该用户当前角色的会话
        self.persistence_manager.delete_session(user_id, current_persona)
        logging.info(f"用户 {user_id} 的会话已被重置。")

    def cleanup_expired_sessions(self):
        """
        清理过期的用户会话和活动记录，防止内存泄露。
        """
        current_time = time.time()
        expired_users = []

        # 找出过期用户
        for user_id, last_activity in self.user_activity.items():
            if current_time - last_activity > self.user_activity_expiry:
                expired_users.append(user_id)

        # 删除过期用户的会话和活动记录
        for user_id in expired_users:
            if user_id in self.sessions:
                del self.sessions[user_id]
            if user_id in self.user_activity:
                del self.user_activity[user_id]
            if user_id in self.session_personas:
                del self.session_personas[user_id]
            logging.info(f"已清理过期用户 {user_id} 的会话")

        # 检查会话数量限制
        if len(self.sessions) > self.max_sessions:
            # 按最后活动时间排序，删除最旧的会话
            session_items = [(user_id, self.user_activity.get(user_id, 0))
                           for user_id in self.sessions.keys()]
            session_items.sort(key=lambda x: x[1])

            # 删除最旧的会话，直到数量符合限制
            sessions_to_remove = len(self.sessions) - self.max_sessions
            for i in range(sessions_to_remove):
                user_id = session_items[i][0]
                del self.sessions[user_id]
                if user_id in self.user_activity:
                    del self.user_activity[user_id]
                if user_id in self.session_personas:
                    del self.session_personas[user_id]
                logging.info(f"已删除最旧的用户会话: {user_id}")

        return len(expired_users)

    async def health_check(self) -> Dict[str, any]:
        """
        健康检查，返回系统状态信息。

        Returns:
            包含系统健康状态的字典
        """
        try:
            # 清理过期会话
            expired_count = self.cleanup_expired_sessions()

            # 获取当前API信息
            api_info = self.api_manager.get_current_api_info()

            # 检查当前API连接
            api_status = ""
            if api_info and api_info.get('name'):
                # 检查当前被选中的API是否被标记为可用
                if api_info.get('available', False):
                    api_status = "正常"
                else:
                    api_status = f"异常 (当前API '{api_info['name']}' 已被标记为不可用)"
            elif self.api_manager.get_available_apis():
                 api_status = "异常 (有可用API但未选择)"
            else:
                api_status = "无可用API客户端"

            # 记录日志，但不发起请求
            logging.info(f"健康检查报告 - API状态: {api_status}, 当前API: {api_info.get('name', '无')}")

            return {
                "total_sessions": len(self.sessions),
                "expired_sessions_cleaned": expired_count,
                "current_api": api_info,
                "available_apis": self.api_manager.get_available_apis(),
                "api_status": api_status,
                "timestamp": time.time()
            }

        except Exception as e:
            logging.error(f"健康检查失败: {e}")
            return {
                "total_sessions": len(self.sessions),
                "expired_sessions_cleaned": 0,
                "current_api": {},
                "available_apis": [],
                "api_status": f"健康检查异常: {str(e)}",
                "timestamp": time.time()
            }

    async def _api_health_check_loop(self):
        """
        API健康检查循环，定期检查所有API的可用性。
        """
        while True:
            try:
                current_time = time.time()
                # 检查所有配置的API
                for api_name, stats in self.api_manager.api_stats.items():
                    # 只检查两种API：
                    # 1. 当前状态为不可用，且已经过了冷却期的
                    # 2. (可选) 或者所有状态为可用的（以防万一它们在外部出问题了）
                    if not stats["available"] and current_time > stats["unavailable_until"]:
                        logging.info(f"API {api_name} 冷却期结束，正在尝试进行健康检查...")
                        is_healthy = await self.api_manager.check_api_health(api_name)

                        if is_healthy:
                            # API从不可用变为可用
                            stats["available"] = True
                            stats["failure_count"] = 0 # 恢复后重置失败计数
                            stats["unavailable_until"] = 0
                            logging.info(f"API {api_name} 通过健康检查，已恢复可用。")
                        else:
                            # 如果健康检查仍然失败，则延长其冷却时间
                            stats["unavailable_until"] = current_time + API_COOLDOWN_PERIOD
                            logging.warning(f"API {api_name} 健康检查失败，将继续禁用 {API_COOLDOWN_PERIOD} 秒。")

                # 等待下次检查
                await asyncio.sleep(API_HEALTH_CHECK_INTERVAL)

            except asyncio.CancelledError:
                logging.info("API健康检查任务被取消")
                break
            except Exception as e:
                logging.error(f"API健康检查循环出错: {e}")
                await asyncio.sleep(API_HEALTH_CHECK_INTERVAL)

    def get_api_status_summary(self) -> Dict:
        """
        获取API状态摘要。

        Returns:
            包含所有API状态的字典
        """
        summary = {}
        for name, config in self.api_manager.api_configs.items():
            stats = self.api_manager.api_stats[name]
            summary[name] = {
                "available": stats["available"],
                "failure_count": stats["failure_count"],
                "success_count": stats["success_count"],
                "last_failure": stats["last_failure"],
                "last_success": stats["last_success"],
                "model": config.get("model"),
                "base_url": config.get("base_url")
            }
        return summary

    def switch_api(self, api_name: str) -> bool:
        """
        手动切换到指定API。

        Args:
            api_name: 目标API名称

        Returns:
            是否切换成功
        """
        return self.api_manager.switch_to_api(api_name)

    # 推理显示控制相关方法

    def toggle_reasoning_display(self, user_id: str) -> str:
        """
        切换用户的推理显示偏好。

        Args:
            user_id: 用户ID

        Returns:
            切换结果消息
        """
        new_preference = self.preference_manager.toggle_user_preference(user_id)
        status = "显示" if new_preference else "隐藏"
        return f"推理显示已切换为：{status}"

    def set_reasoning_display(self, user_id: str, show_reasoning: bool) -> str:
        """
        设置用户的推理显示偏好。

        Args:
            user_id: 用户ID
            show_reasoning: 是否显示推理内容

        Returns:
            设置结果消息
        """
        self.preference_manager.set_user_preference(user_id, show_reasoning)
        status = "显示" if show_reasoning else "隐藏"
        return f"推理显示已设置为：{status}"

    def get_reasoning_display_status(self, user_id: str) -> str:
        """
        获取用户的推理显示状态。

        Args:
            user_id: 用户ID

        Returns:
            当前状态消息
        """
        current_preference = self.preference_manager.get_user_preference(user_id)
        status = "显示" if current_preference else "隐藏"
        return f"当前推理显示状态：{status}"

    def reset_reasoning_preference(self, user_id: str) -> str:
        """
        重置用户的推理显示偏好为默认值。

        Args:
            user_id: 用户ID

        Returns:
            重置结果消息
        """
        self.preference_manager.reset_user_preference(user_id)
        return "推理显示偏好已重置为默认值（隐藏）"

    def handle_reasoning_command(self, user_id: str, command: str) -> str:
        """
        处理推理相关的命令。

        Args:
            user_id: 用户ID
            command: 命令字符串

        Returns:
            命令处理结果
        """
        command = command.strip().lower()

        if command in ["推理开关", "toggle reasoning", "切换推理"]:
            return self.toggle_reasoning_display(user_id)
        elif command in ["推理开", "show reasoning", "显示推理"]:
            return self.set_reasoning_display(user_id, True)
        elif command in ["推理关", "hide reasoning", "隐藏推理"]:
            return self.set_reasoning_display(user_id, False)
        elif command in ["推理状态", "reasoning status", "推理设置"]:
            return self.get_reasoning_display_status(user_id)
        elif command in ["重置推理", "reset reasoning", "推理重置"]:
            return self.reset_reasoning_preference(user_id)
        else:
            return "未知的推理命令。可用命令：推理开关, 显示推理, 隐藏推理, 推理状态, 重置推理"

    def get_system_status(self) -> Dict:
        """
        获取系统状态信息，包含推理管理相关信息。

        Returns:
            包含系统状态的字典
        """
        # 获取基础健康检查信息
        basic_status = {
            "total_sessions": len(self.sessions),
            "current_api": self.api_manager.get_current_api_info(),
            "available_apis": self.api_manager.get_available_apis(),
            "timestamp": time.time()
        }

        # 添加推理管理相关信息
        preference_summary = self.preference_manager.get_preference_summary()
        basic_status.update({
            "reasoning_preferences": preference_summary
        })

        return basic_status


class ReasoningManager:
    """
    推理内容管理器，负责检测、提取和处理推理标签。
    """

    def __init__(self):
        """初始化推理管理器。"""
        # 常见的推理标签模式
        # 在标签前后添加 \s* 来匹配可选的空格和换行符
        self.reasoning_patterns = [
            r'\s*<think>(.*?)</think>\s*',
            r'\s*<thinking>(.*?)</thinking>\s*',
            r'\s*<thinking_out_loud>(.*?)</thinking_out_loud>\s*',
            r'\s*<reasoning>(.*?)</reasoning>\s*',
        ]

        # 编译正则表达式以提高性能
        self.compiled_patterns = [re.compile(pattern, re.DOTALL) for pattern in self.reasoning_patterns]

    def detect_reasoning(self, content: str) -> Tuple[bool, str, str]:
        """
        检测内容中是否包含推理标签。

        Args:
            content: 要检测的内容

        Returns:
            (是否包含推理, 推理内容, 实际回复内容)
        """
        if not content:
            return False, "", ""

        for pattern in self.compiled_patterns:
            matches = pattern.findall(content)
            if matches:
                # 找到推理内容
                reasoning_content = matches[0].strip()

                # 移除推理标签后的内容
                clean_content = pattern.sub('', content).strip()

                # 如果清理后没有内容，返回原始内容
                if not clean_content:
                    clean_content = content

                return True, reasoning_content, clean_content

        return False, "", content

    def format_response(self, content: str, show_reasoning: bool = False) -> str:
        """
        根据用户偏好格式化回复。

        Args:
            content: 原始回复内容
            show_reasoning: 是否显示推理内容

        Returns:
            格式化后的回复
        """
        has_reasoning, reasoning_content, clean_content = self.detect_reasoning(content)

        if not has_reasoning:
            return content

        if show_reasoning:
            # 显示推理内容和实际回复
            return f"🤔 推理过程：\n{reasoning_content}\n\n💬 回复：\n{clean_content}"
        else:
            # 只显示实际回复
            return clean_content

    def extract_reasoning_stats(self, content: str) -> Dict:
        """
        提取推理内容的统计信息。

        Args:
            content: 包含推理的内容

        Returns:
            推理统计信息字典
        """
        has_reasoning, reasoning_content, clean_content = self.detect_reasoning(content)

        if not has_reasoning:
            return {
                "has_reasoning": False,
                "reasoning_length": 0,
                "response_length": len(content),
                "total_length": len(content)
            }

        return {
            "has_reasoning": True,
            "reasoning_length": len(reasoning_content),
            "response_length": len(clean_content),
            "total_length": len(content)
        }


class UserPreferenceManager:
    """
    用户偏好管理器，管理用户的推理显示偏好。
    """

    def __init__(self):
        """初始化用户偏好管理器。"""
        # 用户推理显示偏好，默认为False（不显示推理）
        self.user_preferences: Dict[str, bool] = defaultdict(lambda: False)

        # 全局默认设置
        self.default_show_reasoning = False

    def set_user_preference(self, user_id: str, show_reasoning: bool) -> None:
        """
        设置用户的推理显示偏好。

        Args:
            user_id: 用户ID
            show_reasoning: 是否显示推理内容
        """
        self.user_preferences[user_id] = show_reasoning
        logging.info(f"用户 {user_id} 推理显示偏好已设置为: {'显示' if show_reasoning else '隐藏'}")

    def get_user_preference(self, user_id: str) -> bool:
        """
        获取用户的推理显示偏好。

        Args:
            user_id: 用户ID

        Returns:
            是否显示推理内容
        """
        return self.user_preferences[user_id]

    def toggle_user_preference(self, user_id: str) -> bool:
        """
        切换用户的推理显示偏好。

        Args:
            user_id: 用户ID

        Returns:
            切换后的偏好设置
        """
        current_preference = self.get_user_preference(user_id)
        new_preference = not current_preference
        self.set_user_preference(user_id, new_preference)
        return new_preference

    def reset_user_preference(self, user_id: str) -> None:
        """
        重置用户的推理显示偏好为默认值。

        Args:
            user_id: 用户ID
        """
        if user_id in self.user_preferences:
            del self.user_preferences[user_id]
            logging.info(f"用户 {user_id} 的推理显示偏好已重置为默认值")

    def get_preference_summary(self) -> Dict:
        """
        获取偏好设置摘要。

        Returns:
            包含偏好统计的字典
        """
        total_users = len(self.user_preferences)
        show_reasoning_count = sum(1 for pref in self.user_preferences.values() if pref)
        hide_reasoning_count = total_users - show_reasoning_count

        return {
            "total_users_with_preferences": total_users,
            "users_showing_reasoning": show_reasoning_count,
            "users_hiding_reasoning": hide_reasoning_count,
            "default_setting": self.default_show_reasoning
        }
