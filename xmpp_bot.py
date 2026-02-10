# -*- coding: utf-8 -*-

import logging
import logging.handlers
import asyncio
import time
import threading
import requests
import json
import re
import os
import tempfile
import uuid
import aiofiles
import shutil
import datetime as dt
from pyunit_time import Time
import psutil
import hashlib
from contextlib import contextmanager
from typing import Optional, Tuple, Dict, Set, List
from urllib.parse import urlparse
import slixmpp
from slixmpp.exceptions import IqError, IqTimeout
from PIL import Image
from openai_chatbot import OpenAIChatBot
from proactive_messaging import ProactiveMessenger
from user_holiday_manager import UserHolidayManager
from user_persona_manager import UserPersonaManager
from config import (
    XMPP_JID, XMPP_PASSWORD, XMPP_SERVER_HOST, XMPP_SERVER_PORT,
    DIFY_WORKFLOWS, IMAGE_GENERATION_CONFIGS, IMAGE_GENERATION_DEFAULTS,
    SUPPORTED_IMAGE_SIZES, TEMP_UPLOAD_DIR, SUPPORTED_IMAGE_FORMATS,
    MAX_UPLOAD_SIZE, UPLOAD_TIMEOUT, ACTIVE_PERSONA_NAME
)

class OpenAI_XMPP_Bot(slixmpp.ClientXMPP):
    """
    一个集成了OpenAI聊天功能的XMPP机器人。
    """

    def __init__(self, jid, password, chatbot, persona_manager: UserPersonaManager):
        """
        初始化XMPP机器人。

        Args:
            jid: 机器人的JID。
            password: 机器人的密码。
            chatbot: 用于生成回复的聊天机器人实例。
            persona_manager: 用户角色管理器实例。
        """
        # 确保临时目录存在
        self._ensure_temp_directory()
    
        # 配置验证
        if not jid or not password:
            raise ValueError("XMPP账号配置不完整，请检查config.py文件")
    
        super().__init__(jid, password)
        self.chatbot = chatbot
        # 记录机器人启动时间，用于计算运行时间
        self._start_time = time.time()
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 10
        self.reconnect_delay = 3.0
        self.last_health_check = 0
        self.health_check_interval = 300  # 5分钟
        # 用于缓存文件上传服务的JID，避免重复发现
        self.upload_service_jid = None

        # 消息队列和去重系统 - 防止消息丢失
        self.message_queue = asyncio.PriorityQueue(maxsize=2000)  # 增加队列容量到2000
        self.processing_messages: Set[str] = set()  # 正在处理的消息ID集合
        self.message_stats = {
            'total_received': 0,
            'total_processed': 0,
            'total_failed': 0,
            'received': 0,
            'processed': 0,
            'failed': 0,
            'duplicates': 0,
            'queue_full': 0,
            'commands_processed': 0,
            'commands_failed': 0
        }
        self._message_processor_task = None

        # --- 新增：用户处理锁 ---
        # 用于确保同一时间只有一个任务在处理特定用户的消息
        self.user_processing_locks: Dict[str, asyncio.Lock] = {}

        # --- 新增：指令处理专用锁 ---
        # 指令处理使用独立的锁，避免与其他消息处理互斥
        self.command_processing_lock = asyncio.Lock()
    
        # 使用外部传入的、唯一的角色管理器实例
        self.persona_manager = persona_manager
        # 将唯一的 persona_manager 实例注入到 chatbot 中
        self.chatbot.persona_manager = self.persona_manager

        # 初始化主动消息插件
        self.proactive_messenger = ProactiveMessenger(self, self.chatbot)

    # 注册事件处理器 - 直接注册异步方法（就像用户提供的稳定例子）
        self.add_event_handler("session_start", self.start)
        self.add_event_handler("session_end", self.session_end)
        self.add_event_handler("disconnected", self.disconnected)
        self.add_event_handler("message", self.message)
        self.add_event_handler("failed_auth", self.failed_auth)

        # 注册群聊相关插件
        self.register_plugin('xep_0045')  # Multi-User Chat (MUC) for group chat support

        # 注册必要的XMPP插件（参考官方示例）
        self.register_plugin('xep_0066')  # Out of Band Data
        self.register_plugin('xep_0071')  # XHTML-IM
        self.register_plugin('xep_0128')  # Service Discovery Extensions
        self.register_plugin('xep_0363')  # HTTP File Upload

    def _ensure_temp_directory(self):
        """
        确保临时文件目录存在，并清理旧的临时文件。
        """
        try:
            if not os.path.exists(TEMP_UPLOAD_DIR):
                os.makedirs(TEMP_UPLOAD_DIR, exist_ok=True)
                logging.info(f"创建临时文件目录: {TEMP_UPLOAD_DIR}")
            else:
                logging.info(f"临时文件目录已存在: {TEMP_UPLOAD_DIR}")

            # 清理启动时可能残留的临时文件
            self._cleanup_old_temp_files()
        except Exception as e:
            logging.error(f"初始化临时文件目录失败: {e}")

    def _cleanup_old_temp_files(self):
        """
        清理旧的临时文件（启动时调用）。
        """
        try:
            if os.path.exists(TEMP_UPLOAD_DIR):
                for filename in os.listdir(TEMP_UPLOAD_DIR):
                    file_path = os.path.join(TEMP_UPLOAD_DIR, filename)
                    if os.path.isfile(file_path):
                        try:
                            os.remove(file_path)
                            logging.debug(f"清理旧临时文件: {file_path}")
                        except Exception as e:
                            logging.warning(f"清理旧临时文件失败 {file_path}: {e}")
        except Exception as e:
            logging.error(f"清理旧临时文件时出错: {e}")

    @contextmanager
    def safe_temp_file(self, file_path: str):
        """
        安全的临时文件管理器，确保文件始终被清理。

        Args:
            file_path: 临时文件路径

        Yields:
            临时文件路径
        """
        try:
            yield file_path
        finally:
            self._cleanup_temp_file(file_path)

    async def start(self, event):
        """
        当与服务器的会话开始时被调用。
        """
        try:
            logging.info("会话已开始，正在初始化...")

            # 先停止所有现有任务，确保干净的状态
            await self._stop_all_tasks()

            # 清空用户锁，避免僵尸锁
            self.user_processing_locks.clear()

            self.send_presence()  # 发送在线状态

            # 获取好友列表（带超时保护）
            try:
                await asyncio.wait_for(self.get_roster(), timeout=30.0)
                logging.info("好友列表获取成功")
            except asyncio.TimeoutError:
                logging.warning("获取好友列表超时，继续运行...")

            # 重置重连计数器和统计信息
            self.reconnect_attempts = 0
            self.message_stats = {
                'total_received': 0,
                'total_processed': 0,
                'total_failed': 0,
                'received': 0,
                'processed': 0,
                'failed': 0,
                'duplicates': 0,
                'queue_full': 0,
                'commands_processed': 0,
                'commands_failed': 0
            }

            # 启动消息处理器任务
            self._message_processor_task = asyncio.create_task(self._message_processor_loop())

            # 启动主动消息插件
            self.proactive_messenger.start()

            # 在会话开始后，再启动聊天机器人的后台任务
            self.chatbot.start_async_tasks()

            # 启动健康检查任务
            self._health_check_task = asyncio.create_task(self._health_check_loop())

            logging.info("机器人初始化完成")

        except Exception as e:
            logging.error(f"启动机器人时出错: {e}")
            # 确保在出错时也清理资源
            await self._stop_all_tasks()
            raise
    def session_end(self, event):
        """
        当会话结束时被调用。
        """
        logging.warning("会话意外结束！")
        # 重置重连计数器，开始新的会话周期
        self.reconnect_attempts = 0
        # 使用 create_task 调度重连，而不是 await
        asyncio.create_task(self._handle_reconnect())

    def disconnected(self, event):
        """
        当连接断开时被调用，执行自动重连逻辑。
        """
        logging.warning("与XMPP服务器断开连接。")
        # 使用 create_task 调度重连，而不是 await
        asyncio.create_task(self._handle_reconnect())

    async def _handle_reconnect(self):
        """
        处理重连逻辑的辅助方法。
        """
        if self.reconnect_attempts < self.max_reconnect_attempts:
            self.reconnect_attempts += 1
            # 使用指数退避算法计算下一次重连的延迟时间
            delay = self.reconnect_delay * (2 ** (self.reconnect_attempts - 1))
            logging.info(f"将在 {delay:.2f} 秒后尝试重连 (第 {self.reconnect_attempts}/{self.max_reconnect_attempts} 次)...")

            await asyncio.sleep(delay)

            try:
                logging.info("正在执行重连...")
                # 调用 slixmpp 内置的 reconnect 方法，它会自动处理连接过程
                if self.reconnect():
                    logging.info("重连请求已发送。等待会话开始...")
                    # 重连成功后，session_start 事件会被触发，我们可以在那里重置计数器
                else:
                    logging.error("发送重连请求失败。")

            except Exception as e:
                logging.error(f"重连过程中发生未知错误: {e}")
        else:
            logging.error(f"已达到最大重连次数 ({self.max_reconnect_attempts})，停止重连。")

    async def _stop_all_tasks(self):
        """
        安全停止所有后台任务。
        """
        tasks_to_stop = []

        # 收集需要停止的任务
        if hasattr(self, '_health_check_task') and self._health_check_task and not self._health_check_task.done():
            tasks_to_stop.append(self._health_check_task)
            logging.info("准备停止健康检查任务")

        if hasattr(self, '_message_processor_task') and self._message_processor_task and not self._message_processor_task.done():
            tasks_to_stop.append(self._message_processor_task)
            logging.info("准备停止消息处理器任务")

        # 停止主动消息任务
        if hasattr(self, 'proactive_messenger') and self.proactive_messenger:
            self.proactive_messenger.stop()
            logging.info("准备停止主动消息任务")

        # 停止聊天机器人任务
        if hasattr(self, 'chatbot') and self.chatbot:
            self.chatbot.stop_async_tasks()
            logging.info("准备停止聊天机器人任务")

        # 取消所有收集到的任务
        for task in tasks_to_stop:
            if not task.done():
                task.cancel()
                logging.info(f"已取消任务: {task}")

        # 等待任务真正停止，设置超时避免无限等待
        if tasks_to_stop:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*tasks_to_stop, return_exceptions=True),
                    timeout=10.0
                )
                logging.info(f"所有任务已安全停止，共 {len(tasks_to_stop)} 个任务")
            except asyncio.TimeoutError:
                logging.warning("等待任务停止超时，强制继续")
            except Exception as e:
                logging.error(f"停止任务时发生异常: {e}")

    def _cleanup_resources(self):
        """
        清理各种资源。
        """
        try:
            # 清空用户锁
            if hasattr(self, 'user_processing_locks'):
                lock_count = len(self.user_processing_locks)
                self.user_processing_locks.clear()
                if lock_count > 0:
                    logging.info(f"已清理 {lock_count} 个用户锁")

            # 清空处理中的消息集合
            if hasattr(self, 'processing_messages'):
                msg_count = len(self.processing_messages)
                self.processing_messages.clear()
                if msg_count > 0:
                    logging.info(f"已清理 {msg_count} 个处理中的消息")

            # 清空消息队列（如果需要）
            if hasattr(self, 'message_queue') and not self.message_queue.empty():
                # 注意：清空队列可能导致消息丢失，这里只在重启时清理
                try:
                    while not self.message_queue.empty():
                        try:
                            self.message_queue.get_nowait()
                            self.message_queue.task_done()
                        except asyncio.QueueEmpty:
                            break
                    logging.info("已清理消息队列")
                except Exception as e:
                    logging.warning(f"清理消息队列时出错: {e}")

            # 清理临时文件
            self._cleanup_old_temp_files()

        except Exception as e:
            logging.error(f"清理资源时出错: {e}")

    def _check_connection_status(self):
        """
        检查连接状态的辅助方法。
        """
        try:
            # 多种方式检查连接状态
            if hasattr(self, 'is_connected') and self.is_connected():
                return True

            if hasattr(self, 'state') and self.state.is_connected:
                return True

            if self.boundjid:
                return True

            return False
        except Exception as e:
            logging.debug(f"连接状态检查出错: {e}")
            return False

    async def failed_auth(self, event):
        """
        当身份验证失败时被调用。
        """
        # 将日志级别从 ERROR 降为 WARNING，因为 slixmpp 可能会在回退到其他认证机制后成功连接。
        # 这条日志现在更多是作为一个提醒，表明认证过程不是一帆风顺的。
        logging.warning("XMPP身份验证尝试失败。如果最终未能连接，请检查账号凭据。")
        # 可以在这里添加通知管理员的逻辑

    # --- 修改：消息处理逻辑 - 带队列缓冲和去重机制，支持群聊 ---
    async def message(self, msg):
        """
        接收消息并放入队列进行处理，防止消息丢失。
        """
        try:
            # 安全检查：验证消息基本结构
            if not hasattr(msg, 'get') or not msg.get('body'):
                logging.warning("收到无效消息格式")
                return

            # 支持聊天消息和群聊消息，且非自己发送的消息
            if msg['type'] not in ('chat', 'normal', 'groupchat') or msg['from'] == self.boundjid:
                return

            user_message = msg['body'].strip()

            # 安全检查：空消息过滤
            if not user_message:
                return

            # 群聊消息过滤：只有被@或收到指令时才响应
            if msg['type'] == 'groupchat':
                bot_mentioned = self._is_bot_mentioned(user_message)
                if not bot_mentioned and not user_message.startswith('/'):
                    logging.debug(f"群聊消息未@机器人，忽略: {user_message[:50]}...")
                    return

            # 安全检查：消息长度限制
            if len(user_message) > 4000:
                logging.warning(f"消息过长，已截断: {len(user_message)} 字符")
                user_message = user_message[:4000] + "...(已截断)"

            # 生成消息唯一ID用于去重
            message_id = self._generate_message_id(msg, user_message)

            # 检查是否是重复消息
            if message_id in self.processing_messages:
                self.message_stats['duplicates'] += 1
                logging.debug(f"检测到重复消息，跳过处理: {message_id}")
                return

            # 统计接收到的消息
            self.message_stats['total_received'] += 1

            # 创建消息对象，指令消息标记为高优先级
            is_command = user_message.startswith('/')
            priority = 1 if is_command else 2
            timestamp = time.time()
            message_data = {
                'id': message_id,
                'msg': msg,
                'user_message': user_message,
                'timestamp': timestamp,
                'retry_count': 0,
                'is_command': is_command,
                'priority': priority
            }

            # 尝试放入队列
            try:
                self.message_queue.put_nowait((priority, timestamp, message_data))
                logging.debug(f"消息已放入队列: {message_id} (优先级: {priority})")
            except asyncio.QueueFull:
                self.message_stats['queue_full'] += 1
                logging.warning(f"消息队列已满，丢弃消息: {message_id}")
                # 尝试等待一小段时间后重试
                try:
                    await asyncio.wait_for(self.message_queue.put((priority, timestamp, message_data)), timeout=1.0)
                    logging.debug(f"消息队列等待后成功放入: {message_id}")
                except asyncio.TimeoutError:
                    logging.error(f"消息队列持续满载，丢弃消息: {message_id}")

        except Exception as e:
            logging.error(f"消息接收处理过程中发生严重错误: {e}")

    def _generate_message_id(self, msg, user_message: str) -> str:
        """
        生成消息唯一ID用于去重。

        Args:
            msg: 原始消息对象
            user_message: 消息内容

        Returns:
            消息唯一ID
        """
        # 使用消息发送者、消息ID和内容生成哈希
        sender = str(msg['from'])
        msg_id = msg.get('id', '')
        content_hash = hashlib.md5(user_message.encode('utf-8')).hexdigest()[:8]

        message_key = f"{sender}:{msg_id}:{content_hash}"
        return hashlib.md5(message_key.encode('utf-8')).hexdigest()

    def _is_bot_mentioned(self, message: str) -> bool:
        """
        检查消息是否@了机器人。

        Args:
            message: 消息内容

        Returns:
            是否被@了机器人
        """
        # 获取机器人昵称（从JID中提取）
        bot_nickname = str(self.boundjid).split('@')[0] if self.boundjid else ""

        # 常见的@格式
        mention_patterns = [
            f"@{bot_nickname}",  # @机器人昵称
            f"@{str(self.boundjid)}",  # @机器人完整JID
            f"{bot_nickname}:",  # 机器人昵称:
            f"{bot_nickname}，",  # 机器人昵称，
            f"{bot_nickname},",  # 机器人昵称,
        ]

        message_lower = message.lower()
        return any(pattern.lower() in message_lower for pattern in mention_patterns)
    
    def _get_user_lock(self, user_id: str) -> asyncio.Lock:
        """获取或创建用户锁"""
        if user_id not in self.user_processing_locks:
            self.user_processing_locks[user_id] = asyncio.Lock()
        return self.user_processing_locks[user_id]

    def _collect_user_messages(self, user_id: str) -> List[Dict]:
        """从队列中收集指定用户的所有连续消息"""
        collected = []
        remaining = []
        # 检查队列中是否有待处理项
        while not self.message_queue.empty(): # PriorityQueue.empty() 是可靠的
            try:
                priority, timestamp, item_data = self.message_queue.get_nowait()
                msg_user_id = str(item_data['msg']['from']).split('/')[0]
                if msg_user_id == user_id:
                    collected.append(item_data)
                else:
                    remaining.append((priority, timestamp, item_data))
            except asyncio.QueueEmpty:
                break
        
        # 将不属于该用户的消息放回队列
        for priority, timestamp, item in remaining:
            self.message_queue.put_nowait(item)
            
        return collected

    async def _message_processor_loop(self):
        """
        消息处理器循环。
        此版本引入了用户锁，确保同一时间只处理一个用户的消息，
        并能合并在AI响应期间用户发送的多条消息。
        指令消息绕过用户锁，直接优先处理。
        """
        logging.info("消息处理器循环已启动 (带用户锁和消息合并功能，指令消息优先处理)")

        while True:
            try:
                # 从优先级队列获取消息，它会返回 (priority, timestamp, data)
                _priority, _timestamp, message_data = await self.message_queue.get()
                user_id = str(message_data['msg']['from']).split('/')[0]

                # 指令消息绕过用户锁，直接优先处理
                if message_data.get('is_command', False):
                    logging.info(f"检测到指令消息，绕过用户锁直接处理: {message_data['user_message'][:50]}...")
                    # 指令消息直接进入异步指令处理，不受用户锁限制
                    asyncio.create_task(self._handle_command_async(message_data['msg']))
                    # 标记任务完成
                    self.message_queue.task_done()
                    continue

                # 获取用户锁（仅对普通消息）
                user_lock = self._get_user_lock(user_id)

                # 尝试获取锁，如果锁已被占用，则说明有任务正在处理该用户的消息，
                # 我们只需将消息放回队列，等待当前任务处理即可。
                if user_lock.locked():
                    # 将消息放回队列，让正在处理的循环来合并它
                    await self.message_queue.put((_priority, _timestamp, message_data))
                    # 短暂休眠，避免在锁被占用时CPU空转
                    await asyncio.sleep(0.5)
                    continue

                # 如果没有被锁，则为此用户启动一个新的处理循环
                asyncio.create_task(self._user_message_handler(user_id, message_data))

            except asyncio.CancelledError:
                logging.info("消息处理器循环被取消")
                break
            except Exception as e:
                logging.error(f"消息处理器循环出错: {e}")
                await asyncio.sleep(1.0)  # 出错后短暂等待

    async def _user_message_handler(self, user_id: str, initial_message_data: Dict):
        """
        专门处理单个用户所有连续消息的循环。
        它会持有用户锁，直到处理完该用户在队列中的所有消息。
        """
        user_lock = self._get_user_lock(user_id)
        async with user_lock:
            logging.info(f"已锁定用户 {user_id}，开始处理消息...")
            
            # 将初始消息放入一个列表中，以便与后续消息一起处理
            all_user_messages = [initial_message_data]

            while True:
                # 收集当前队列中该用户的所有消息
                all_user_messages.extend(self._collect_user_messages(user_id))

                if not all_user_messages:
                    # 如果在检查期间没有发现新消息，则退出循环
                    logging.info(f"用户 {user_id} 队列已空，准备释放锁。")
                    break

                # 合并消息内容
                combined_content = "\n".join([msg_data['user_message'] for msg_data in all_user_messages])
                # 使用第一条消息作为基础来回复
                base_msg_obj = all_user_messages[0]['msg']
                
                # 清空列表，为下一轮合并做准备
                processed_ids = {msg_data['id'] for msg_data in all_user_messages}
                all_user_messages.clear()

                logging.info(f"为用户 {user_id} 合并了 {len(processed_ids)} 条消息进行处理。")

                # 创建一个合并后的消息数据包用于处理
                merged_message_data = {
                    'id': f"merged_{user_id}_{int(time.time())}",
                    'msg': base_msg_obj,
                    'user_message': combined_content,
                    'timestamp': time.time()
                }

                try:
                    # 调用核心处理逻辑
                    await self._process_message(merged_message_data)
                    self.message_stats['processed'] += len(processed_ids)
                except Exception as e:
                    self.message_stats['failed'] += len(processed_ids)
                    logging.error(f"处理用户 {user_id} 的合并消息时出错: {e}")
                    # 即使出错，也应该继续检查是否有新消息，而不是直接中断
                finally:
                    # 标记队列中的任务已完成
                    for _ in range(len(processed_ids)):
                        self.message_queue.task_done()


    async def _process_message(self, message_data: dict):
        """
        处理单条消息的核心逻辑。

        Args:
            message_data: 消息数据字典
        """
        msg = message_data['msg']
        user_message = message_data['user_message']
        is_command = message_data.get('is_command', False)

        # 检查消息是否以'/'开头，如果是，则视为指令
        if user_message.startswith('/') or is_command:
            # 将消息交给专门的指令处理函数，使用独立锁
            await self._handle_command_async(msg)
            return

        # 如果不是指令，则作为普通对话，交给AI处理
        # 根据消息类型确定用户ID
        if msg['type'] == 'groupchat':
            # 群聊消息格式：room@conference.server/user_nickname
            from_jid = str(msg['from'])
            if '/' in from_jid:
                room_jid, user_nickname = from_jid.split('/', 1)
                user_id = f"{room_jid}/{user_nickname}"  # 群聊中用户唯一标识
            else:
                user_id = from_jid
        else:
            # 原有的私聊用户ID提取逻辑
            user_id = str(msg['from']).split('/')[0]

        # 安全检查：用户ID格式验证
        if not user_id or '@' not in user_id:
            logging.warning(f"无效的用户ID格式: {user_id}")
            return

        logging.info(f"开始处理来自 {user_id} 的消息: {user_message[:100]}{'...' if len(user_message) > 100 else ''}")

        # 处理消息并发送回复
        max_retries = 3
        for attempt in range(max_retries):
            try:
                ai_response = await self.chatbot.get_response(user_id, user_message)

                # 安全检查：回复内容验证
                if not ai_response or not ai_response.strip():
                    logging.warning("收到空的AI回复，使用默认回复")
                    ai_response = "抱歉，我暂时无法给出回复，请稍后再试。"

                # 回复长度检查
                if len(ai_response) > 4000:
                    logging.warning(f"AI回复过长，已截断: {len(ai_response)} 字符")
                    ai_response = ai_response[:4000] + "...(回复过长，已截断)"

                msg.reply(ai_response).send()
                logging.info(f"已回复 {user_id}: {ai_response[:100]}{'...' if len(ai_response) > 100 else ''}")
                break  # 成功处理，退出重试循环

            except Exception as e:
                logging.error(f"处理用户消息时出错 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt == max_retries - 1:
                    # 最终失败，发送错误回复
                    try:
                        error_reply = "抱歉，处理您的消息时遇到了问题，请稍后再试。"
                        msg.reply(error_reply).send()
                    except Exception as reply_error:
                        logging.error(f"发送错误回复也失败了: {reply_error}")
                else:
                    # 等待后重试
                    await asyncio.sleep(1.0 * (attempt + 1))

    # --- 新增：指令处理函数 ---
    async def handle_command(self, msg):
        """
        处理所有以'/'开头的用户指令。
        """
        user_id = str(msg['from']).split('/')[0]
        # 将指令转为小写，以便不区分大小写地匹配
        command = msg['body'].strip().lower()

        logging.info(f"收到来自 {user_id} 的指令: {command}")

        # 使用 if/elif/else 结构来处理不同的指令
        if command == "/reset":
            self.chatbot.reset_session(user_id)
            reply_text = "哼，过去的观测数据已经没有参考价值了。会话已重置，现在可以开始新的实验了。"
            msg.reply(reply_text).send()
            logging.info(f"已为用户 {user_id} 重置会话。")

        elif command == "/help":
            # 提供详细的帮助信息，按功能分类组织
            reply_text = "🤖 XMPP AI机器人 - 帮助指南\n"
            reply_text += "=" * 40 + "\n\n"

            # 基础对话功能
            reply_text += "💬 基础对话功能：\n"
            reply_text += "• 发送任意消息 - 与AI进行对话\n"
            reply_text += "• /reset - 清空当前对话记忆，开始新对话\n\n"
            reply_text += "• /memory - 查看AI对当前对话的记忆摘要\n\n"

            # 推理控制功能
            reply_text += "🧠 推理控制功能：\n"
            reply_text += "• /推理开关 - 切换推理过程显示开关\n"
            reply_text += "• /显示推理 - 开启推理过程显示\n"
            reply_text += "• /隐藏推理 - 关闭推理过程显示\n"
            reply_text += "• /推理状态 - 查看当前推理显示设置\n"
            reply_text += "• /重置推理 - 重置推理偏好设置\n\n"

            # 系统状态功能
            reply_text += "🔧 系统状态功能：\n"
            reply_text += "• /status - 显示机器人运行状态\n"
            reply_text += "• /msgstats - 显示消息处理统计\n"
            reply_text += "• /api status - 显示API服务状态\n"
            reply_text += "• /api switch <名称> - 切换到指定API\n"
            reply_text += "  示例：/api switch primary\n\n"

            # Dify工作流功能
            reply_text += "🔄 Dify工作流功能：\n"
            reply_text += "• /dify list - 列出所有可用工作流\n"
            reply_text += "• /dify <工作流名称> [参数] [查询] - 执行指定工作流\n"
            reply_text += "  示例：/dify 每日热点 result_num=10 今天有什么新闻\n\n"

            # 图片生成功能
            reply_text += "🎨 图片生成功能：\n"
            reply_text += "• /t2img <描述> [尺寸标签] [参数设置] - 生成AI图片（使用AI优化提示词）\n"
            reply_text += "• /t2img raw <描述> [尺寸标签] [参数设置] - 生成AI图片（跳过提示词优化，直接使用原始描述）\n"
            reply_text += "  基础用法：/t2img 一只可爱的小猫\n"
            reply_text += "  绕过优化：/t2img raw 一只可爱的小猫\n"
            reply_text += "  高级用法：/t2img 美丽的风景 [3:4] batch_size=2 steps=30\n\n"

            # 尺寸标签说明
            reply_text += "📏 支持的尺寸标签：\n"
            reply_text += "• [1:1] - 1024x1024 (默认，正方形)\n"
            reply_text += "• [3:4] - 768x1024 (竖版)\n"
            reply_text += "• [1:2] - 720x1440 (竖版长图)\n"
            reply_text += "• [9:16] - 720x1280 (竖版海报)\n\n"

            # 参数设置说明
            reply_text += "⚙️ 支持的生成参数：\n"
            reply_text += "• batch_size=<数字> - 生成图片数量 (1-4)\n"
            reply_text += "• steps=<数字> - 推理步数 (1-100)\n"
            reply_text += "• scale=<数字> - 引导比例 (0-20)\n\n"

            # 使用提示
            reply_text += "💡 使用提示：\n"
            reply_text += "• 指令不区分大小写\n"
            reply_text += "• 参数超出有效范围会被忽略\n"
            reply_text += "• 现代XMPP客户端可直接显示生成的图片\n"
            reply_text += "• 图片自动上传到XMPP服务器，永久保存\n"
            reply_text += "• 同时提供原始链接（1小时有效）作为备选方案\n"
            reply_text += "• 工作流执行可能需要一些时间，请耐心等待\n\n"

            # 定时任务与提醒功能
            reply_text += "⏰ 定时任务与提醒功能：\n"
            reply_text += "• **主动消息**: 机器人会根据配置定时发送问候、天气预报等。\n"
            reply_text += "• **/remind**: 设置一个一次性的临时提醒。\n"
            reply_text += "  格式: `/remind <时间描述> <提醒内容>`\n\n"
            reply_text += "  **时间描述示例**:\n"
            reply_text += "  - `15分钟后`\n"
            reply_text += "  - `明天上午10点`\n"
            reply_text += "  - `今晚8点` 或 `晚上8点`\n"
            reply_text += "  - `后天下午3点半`\n"
            reply_text += "  - `下周一早上7点`\n"
            reply_text += "  - `2025-12-25 20:00`\n\n"
            reply_text += "  💡 **重要提示**: 如果只说“8点”，分钟和秒数可能会沿用当前时间。为确保精确，请使用“8点整”、“8点0分”或“上午8:00”这样的具体描述。\n\n"

            # 节日提醒与管理
            reply_text += f"{self._get_holiday_help_text()}\n\n"

            # 角色管理功能
            reply_text += f"{self._get_persona_help_text()}\n\n"

            reply_text += "=" * 40 + "\n"
            reply_text += "有任何问题请联系管理员。"

            msg.reply(reply_text).send()

        elif command == "/dify list":
            # 列出可用工作流
            await self.handle_dify_list(msg)

        elif command.startswith("/dify "):
            # 处理Dify API指令
            await self.handle_dify_command(msg)

        elif command == "/status":
            # 显示机器人状态信息
            try:
                status_info = self.get_status_info()
                uptime_seconds = status_info['uptime']
                uptime_str = f"{int(uptime_seconds // 3600)}小时 {int((uptime_seconds % 3600) // 60)}分钟"

                reply_text = f"机器人状态：\n" \
                           f"连接状态: {'已连接' if status_info['xmpp_connected'] else '未连接'}\n" \
                           f"JID: {status_info['xmpp_jid'] or '未知'}\n" \
                           f"活跃会话数: {status_info['chatbot_sessions']}\n" \
                           f"重连次数: {status_info['reconnect_attempts']}\n" \
                           f"运行时间: {uptime_str}\n" \
                           f"内存占用: {status_info['memory_usage']:.2f} MB\n" \
                           f"CPU占用: {status_info['cpu_usage']:.1f} %"
                msg.reply(reply_text).send()
            except Exception as e:
                logging.error(f"获取状态信息失败: {e}")
                msg.reply("抱歉，无法获取状态信息。").send()

        elif command == "/msgstats":
            # 显示消息处理统计信息
            try:
                stats = self.message_stats
                queue_size = self.message_queue.qsize()
                max_size = self.message_queue.maxsize

                reply_text = "消息处理统计：\n" \
                           f"接收消息数: {stats['received']}\n" \
                           f"成功处理: {stats['processed']}\n" \
                           f"处理失败: {stats['failed']}\n" \
                           f"重复消息: {stats['duplicates']}\n" \
                           f"队列满载: {stats['queue_full']}\n" \
                           f"处理中: {len(self.processing_messages)}\n" \
                           f"指令成功: {stats['commands_processed']}\n" \
                           f"指令失败: {stats['commands_failed']}\n" \
                           f"队列大小: {queue_size}/{max_size}"

                # 计算成功率
                total_processed = stats['processed'] + stats['failed']
                if total_processed > 0:
                    success_rate = (stats['processed'] / total_processed) * 100
                    reply_text += f"\n消息成功率: {success_rate:.1f}%"
                else:
                    reply_text += "\n消息成功率: 暂无数据"

                # 计算指令成功率
                total_commands = stats['commands_processed'] + stats['commands_failed']
                if total_commands > 0:
                    command_success_rate = (stats['commands_processed'] / total_commands) * 100
                    reply_text += f"\n指令成功率: {command_success_rate:.1f}%"
                else:
                    reply_text += "\n指令成功率: 暂无数据"

                # 队列健康度警告
                if max_size > 0:
                    queue_usage = (queue_size / max_size) * 100
                    if queue_usage > 80:
                        reply_text += f"\n⚠️ 队列使用率: {queue_usage:.1f}% (较高)"
                    elif queue_usage > 50:
                        reply_text += f"\n📊 队列使用率: {queue_usage:.1f}% (中等)"
                    else:
                        reply_text += f"\n✅ 队列使用率: {queue_usage:.1f}% (正常)"

                msg.reply(reply_text).send()
            except Exception as e:
                logging.error(f"获取消息统计失败: {e}")
                msg.reply("抱歉，无法获取消息统计信息。").send()

        elif command == "/api status":
            # 显示API状态信息
            await self.handle_api_status(msg)

        elif command.startswith("/api switch "):
            # 切换API
            await self.handle_api_switch(msg)

        elif command in ["/推理开关", "/toggle reasoning", "/切换推理"]:
            # 切换推理显示
            user_id = str(msg['from']).split('/')[0]
            result = self.chatbot.toggle_reasoning_display(user_id)
            msg.reply(result).send()

        elif command in ["/显示推理", "/show reasoning", "/推理开"]:
            # 开启推理显示
            user_id = str(msg['from']).split('/')[0]
            result = self.chatbot.set_reasoning_display(user_id, True)
            msg.reply(result).send()

        elif command in ["/隐藏推理", "/hide reasoning", "/推理关"]:
            # 关闭推理显示
            user_id = str(msg['from']).split('/')[0]
            result = self.chatbot.set_reasoning_display(user_id, False)
            msg.reply(result).send()

        elif command in ["/推理状态", "/reasoning status", "/推理设置"]:
            # 查看推理显示状态
            user_id = str(msg['from']).split('/')[0]
            result = self.chatbot.get_reasoning_display_status(user_id)
            msg.reply(result).send()

        elif command in ["/重置推理", "/reset reasoning", "/推理重置"]:
            # 重置推理偏好
            user_id = str(msg['from']).split('/')[0]
            result = self.chatbot.reset_reasoning_preference(user_id)
            msg.reply(result).send()

        elif command.startswith("/t2img ") or command.startswith("/img "):
            # 处理图片生成指令
            await self.handle_image_generation(msg)
        
        elif command.startswith("/remind "):
            # 处理临时提醒指令
            await self.handle_remind_command(msg)

        elif command.startswith("/holiday "):
            # 处理节日管理指令
            await self.handle_holiday_command(msg)

        elif command.startswith("/persona "):
            # 处理角色管理指令
            await self.handle_persona_command(msg)

        elif command == "/persona":
            # 处理没有子命令的情况
            reply_text = self._get_persona_help_text()
            msg.reply(reply_text).send()

        elif command == "/memory":
            # 查看当前记忆摘要
            summary = self.chatbot.get_memory_summary(user_id)
            msg.reply(summary).send()
            logging.info(f"已向用户 {user_id} 发送记忆摘要。")

    # --- 新增：异步指令处理方法 ---
    async def _handle_command_async(self, msg):
        """
        异步处理指令，使用独立的锁避免与其他消息处理互斥。

        Args:
            msg: 消息对象
        """
        async with self.command_processing_lock:
            try:
                # 更新统计信息
                self.message_stats['commands_processed'] += 1

                # 调用原有的指令处理逻辑
                await self.handle_command(msg)

                logging.info(f"指令处理完成: {msg['body'][:50]}...")

            except Exception as e:
                self.message_stats['commands_failed'] += 1
                logging.error(f"指令处理失败: {e}")
                # 发送错误回复
                try:
                    error_reply = "抱歉，处理指令时遇到了问题，请稍后再试。"
                    msg.reply(error_reply).send()
                except Exception as reply_error:
                    logging.error(f"发送指令错误回复也失败了: {reply_error}")

    # --- 新增：主动发送消息方法 ---
    async def send_proactive_message(self, to_jid: str, message: str):
        """
        主动向指定用户发送消息。

        Args:
            to_jid: 目标用户的JID (e.g., "user@example.com")
            message: 要发送的消息内容
        """
        try:
            # 确保JID是裸JID
            bare_jid = str(to_jid).split('/')[0]
            self.send_message(mto=bare_jid, mbody=message, mtype='chat')
            logging.info(f"已向 {bare_jid} 主动发送消息: {message[:50]}...")
        except Exception as e:
            logging.error(f"向 {to_jid} 主动发送消息失败: {e}")


    async def handle_remind_command(self, msg):
        """
        处理 /remind 指令，设置一个临时的提醒任务。
        格式: /remind <时间描述> <提醒内容>
        例如: /remind 15分钟后 提醒我开会
        """
        reminder_message = ""
        try:
            # 直接尝试获取结果
            reminder_message = re.search(r"^/remind\s+.*?\s+(.*)$", msg['body'], re.DOTALL).group(1)
        except AttributeError:
            # 如果 re.search 找不到匹配，返回 None，调用 .group(1) 会触发 AttributeError
            reply_text = "无法识别您提供的时间，请说得更清楚一点哦。格式: /remind <时间描述> <提醒内容>\n例如：/remind 15分钟后 提醒我追番"
            msg.reply(reply_text).send()
            return

        command_content = msg['body'].strip()[8:].strip() # 移除 /remind
        user_jid = str(msg['from']).split('/')[0]


        if not command_content:
            reply_text = "指令格式错误，你是笨蛋吗？\n\n正确格式：/remind <时间描述> <提醒内容>\n例如：/remind 10分钟后 去喝茶"
            msg.reply(reply_text).send()
            return

        try:
            original_content = command_content
            if original_content != command_content:
                logging.info(f"提醒指令预处理: '{original_content}' -> '{command_content}'")
        except Exception as e:
            logging.warning(f"预处理提醒指令时出错: {e}, 将使用原始输入。")
        # 使用 pyunit-time 解析中文时间表达式
        current_time = dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        parsed_result = Time(current_time).parse(command_content)
        logging.info(f"解析提醒时间: {parsed_result}")

        if not parsed_result:
            reply_text = "无法识别你提供的时间，这种不严谨的表述...啧。说清楚一点，例如：'10分钟后', '明天上午9点', '2小时后'"
            msg.reply(reply_text).send()
            return

        target_time_str = parsed_result[0]['keyDate']
        target_time = dt.datetime.strptime(target_time_str, '%Y-%m-%d %H:%M:%S')
        
        # 后处理：修正 pyunit-time 对下午时间的错误解析
        target_time = self._fix_time_period_interpretation(command_content, target_time)

        if not reminder_message or not reminder_message.strip():
            reply_text = "忘记告诉我需要提醒什么事情了哦。\n\n正确格式：/remind <时间描述> <提醒内容>"
            msg.reply(reply_text).send()
            return

        now = dt.datetime.now()
        delay_seconds = (target_time - now).total_seconds()

        if delay_seconds <= 0:
            reply_text = "唔...这个时间好像已经过去了呢，换个未来的时间吧？"
            msg.reply(reply_text).send()
            return
        
        logging.info(f"用户 {user_jid} 设置了一个临时提醒: {reminder_message}")

        # 调用 ProactiveMessenger 来安排任务
        await self.proactive_messenger.add_temporary_task(delay_seconds, user_jid, reminder_message)

        # 向用户发送确认信息
        confirmation_text = f"哼，知道了。我会在 {target_time.strftime('%Y-%m-%d %H:%M:%S')} 提醒你\"{reminder_message}\"的。才、才不是因为关心你，只是为了不打乱实验安排而已！"
        msg.reply(confirmation_text).send()

    def _fix_time_period_interpretation(self, command_content: str, target_time: dt.datetime) -> dt.datetime:
        """
        修正 pyunit-time 对时间段的错误解析
        
        Args:
            command_content: 原始时间描述
            target_time: 解析后的时间
            
        Returns:
            修正后的时间
        """
        try:
            hour = target_time.hour
            
            # 修正下午时间 - pyunit-time 有时会错误地将下午时间解析为上午
            if "下午" in command_content and hour < 12:
                # 如果是下午时间但解析为上午，则加12小时
                corrected_time = target_time + dt.timedelta(hours=12)
                logging.info(f"修正下午时间解析: {target_time.strftime('%H:%M')} -> {corrected_time.strftime('%H:%M')}")
                return corrected_time
            
            # 修正晚上时间 - 确保晚上时间在18点之后
            elif "晚上" in command_content and hour < 18:
                if hour < 6:  # 如果解析为凌晨，可能是"今晚"被误解
                    corrected_time = target_time + dt.timedelta(hours=12)
                    logging.info(f"修正晚上时间解析: {target_time.strftime('%H:%M')} -> {corrected_time.strftime('%H:%M')}")
                    return corrected_time
                else:  # 如果解析为上午，调整为晚上
                    corrected_time = target_time + dt.timedelta(hours=12)
                    if corrected_time.hour < 18:
                        corrected_time = corrected_time.replace(hour=18 + (hour % 12))
                    logging.info(f"修正晚上时间解析: {target_time.strftime('%H:%M')} -> {corrected_time.strftime('%H:%M')}")
                    return corrected_time
            
            # 其他情况不需要修正
            return target_time
            
        except Exception as e:
            logging.warning(f"修正时间解析时出错: {e}，使用原始解析结果")
            return target_time

    async def handle_image_generation(self, msg):
        """
        处理图片生成指令。

        Args:
            msg: 消息对象
        """
        try:
            user_id = str(msg['from']).split('/')[0]
            command_content = msg['body'].strip()

            # 检查是否是绕过优化的指令
            is_raw_mode = False
            if command_content.startswith("/t2img raw "):
                is_raw_mode = True
                prompt = command_content[11:].strip()  # 移除 "/t2img raw "
            elif command_content.startswith("/img raw "):
                is_raw_mode = True
                prompt = command_content[9:].strip()  # 移除 "/img raw "
            elif command_content.startswith("/t2img no-optimize "):
                is_raw_mode = True
                prompt = command_content[19:].strip()  # 移除 "/t2img no-optimize "
            elif command_content.startswith("/img no-optimize "):
                is_raw_mode = True
                prompt = command_content[17:].strip()  # 移除 "/img no-optimize "
            else:
                # 移除指令前缀（/t2img 或 /img）
                if command_content.startswith("/t2img "):
                    prompt = command_content[7:].strip()
                elif command_content.startswith("/img "):
                    prompt = command_content[5:].strip()
                else:
                    prompt = command_content

            if not prompt:
                reply_text = "图片生成指令格式错误，你是笨蛋吗？\n\n正确格式：\n/t2img <描述> [尺寸标签] [参数设置] - 使用AI优化提示词\n/t2img raw <描述> [尺寸标签] [参数设置] - 直接使用原始描述\n例如：\n/t2img 一只可爱的小猫 [1:1]\n/t2img raw 一只可爱的小猫 [1:1]\n/t2img 美丽的风景 [3:4] batch_size=2 steps=30\n\n支持的尺寸标签：\n[1:1] - 1024x1024 (默认)\n[3:4] - 768x1024\n[1:2] - 720x1440\n[9:16] - 720x1280\n\n支持的参数：\nbatch_size=<数字> - 生成图片数量 (1-4)\nsteps=<数字> - 推理步数 (1-100)\nscale=<数字> - 引导比例 (0-20)"
                msg.reply(reply_text).send()
                return

            # 解析尺寸参数和自定义参数
            size_format = "1024x1024"  # 默认尺寸
            prompt_text = prompt
            custom_params = {}

            # 检查是否有尺寸标签
            size_pattern = r'\[(\d+:\d+)\]'
            size_match = re.search(size_pattern, prompt)

            if size_match:
                ratio = size_match.group(1)
                size_format = self._get_size_from_ratio(ratio)
                # 从提示词中移除尺寸标签
                prompt_text = re.sub(size_pattern, '', prompt).strip()

            # 解析自定义参数 (batch_size=X, steps=X, scale=X)
            param_patterns = {
                'batch_size': r'batch_size=(\d+)',
                'steps': r'steps=(\d+)',
                'scale': r'scale=([\d.]+)'
            }

            for param_name, pattern in param_patterns.items():
                match = re.search(pattern, prompt_text)
                if match:
                    value = match.group(1)
                    try:
                        if param_name == 'batch_size':
                            val = int(value)
                            if 1 <= val <= 4:
                                custom_params[param_name] = val
                        elif param_name == 'steps':
                            val = int(value)
                            if 1 <= val <= 100:
                                custom_params[param_name] = val
                        elif param_name == 'scale':
                            val = float(value)
                            if 0 <= val <= 20:
                                custom_params[param_name] = val

                        # 从提示词中移除参数
                        prompt_text = re.sub(pattern, '', prompt_text).strip()
                    except ValueError:
                        logging.warning(f"无效的参数值: {param_name}={value}")

            if not prompt_text:
                reply_text = "描述内容不能为空，你到底想生成什么？"
                msg.reply(reply_text).send()
                return

            # 显示参数信息
            params_info = ""
            if custom_params:
                params_info = "\n参数：" + ", ".join([f"{k}={v}" for k, v in custom_params.items()])

            # 显示模式信息，用角色的口吻
            mode_info = " (哼，既然你坚持，就用你的原始描述好了)" if is_raw_mode else " (正在调用我的天才大脑进行优化...)"

            # 发送开始生成的提示
            reply_text = f"开始生成图片：{prompt_text[:50]}{'...' if len(prompt_text) > 50 else ''}\n尺寸：{size_format}{params_info}\n{mode_info}\n给我安静地等着。"
            msg.reply(reply_text).send()

            logging.info(f"开始生成图片: {prompt_text}, size: {size_format}, params: {custom_params}, user: {user_id}, raw_mode: {is_raw_mode}")

            # 启动异步图片生成任务
            asyncio.create_task(self._generate_image_async(prompt_text, size_format, custom_params, msg, user_id, is_raw_mode))

        except Exception as e:
            logging.error(f"处理图片生成指令失败: {e}")
            msg.reply("抱歉，处理图片生成指令时遇到了问题。").send()

    def _get_size_from_ratio(self, ratio: str) -> str:
        """
        根据比例标签获取实际尺寸。

        Args:
            ratio: 比例标签，如 "1:1", "3:4"

        Returns:
            实际尺寸，如 "1024x1024"
        """
        return SUPPORTED_IMAGE_SIZES.get(ratio, SUPPORTED_IMAGE_SIZES.get("1:1"))

    async def _generate_image_async(self, prompt: str, size: str, custom_params: dict, original_msg, user_id: str, is_raw_mode: bool = False):
        """
        异步生成图片（支持上传到XMPP）。

        Args:
            prompt: 图片描述
            size: 图片尺寸
            custom_params: 用户自定义参数
            original_msg: 原始消息对象
            user_id: 用户ID
            is_raw_mode: 是否为原始模式（跳过提示词优化）
        """
        temp_file_path = None
        try:
            # 第一步：优化提示词
            try:
                optimized_prompt = await self._optimize_prompt(prompt, user_id, is_raw_mode, size)
                logging.info(f"提示词优化完成: '{prompt}' -> '{optimized_prompt}' (原始模式: {is_raw_mode}, 尺寸: {size})")
            except Exception as e:
                logging.warning(f"提示词优化失败，使用原始提示词: {e}")
                optimized_prompt = prompt

            # 第二步：生成图片
            try:
                image_url = await self._generate_image(optimized_prompt, size, custom_params)
                logging.info(f"图片生成完成: {image_url}")

                # 显示使用的参数
                params_info = ""
                if custom_params:
                    params_info = "\n参数：" + ", ".join([f"{k}={v}" for k, v in custom_params.items()])

                # 第三步：尝试下载并上传到XMPP
                xmpp_uri = None
                try:
                    # 下载图片到临时文件
                    temp_file_path, file_ext = await self._download_image(image_url)

                    # 生成友好的文件名
                    file_name = f"ai_image_{int(time.time())}{file_ext}"

                    # 上传到XMPP服务器
                    xmpp_uri = await self._upload_to_xmpp(temp_file_path, file_name, user_id)
                    logging.info(f"图片上传到XMPP成功: {xmpp_uri}")

                    # 发送文本描述消息（不包含链接）
                    if is_raw_mode is True:
                        text_reply = f"🎨 图片生成完成。\n\n📝 原始描述：{prompt}\n📏 尺寸：{size}{params_info}\n\n💡 图片已上传到服务器，自己看吧。"
                    else:
                        text_reply = f"🎨 图片生成完成。\n\n📝 原始描述：{prompt}\n🔬 优化结果：{optimized_prompt}\n📏 尺寸：{size}{params_info}\n\n💡 图片已上传到服务器，自己看吧。"
                    original_msg.reply(text_reply).send()

                    # 单独发送图片消息
                    self._send_image_message(original_msg, xmpp_uri)

                    # 上传成功后立即清理临时文件
                    await self._cleanup_temp_file(temp_file_path)
                    temp_file_path = None

                except Exception as upload_error:
                    logging.warning(f"图片上传到XMPP失败，回退到使用原始链接: {upload_error}")

                    # 发送成功结果（仅包含原始链接）
                    if is_raw_mode is True:
                        success_reply = f"🎨 图片生成完成。\n\n📝 原始描述：{prompt}\n📏 尺寸：{size}{params_info}\n\n🖼️ [图片]\n{image_url}\n\n⚠️ 啧，上传到服务器失败了，只能给你原始链接了。\n💡 如果图片无法直接显示，就自己点开看。\n⏰ 链接只有1小时有效期，自己看着办。"
                    else:
                        success_reply = f"🎨 图片生成完成。\n\n📝 原始描述：{prompt}\n🔬 优化结果：{optimized_prompt}\n📏 尺寸：{size}{params_info}\n\n🖼️ [图片]\n{image_url}\n\n⚠️ 啧，上传到服务器失败了，只能给你原始链接了。\n💡 如果图片无法直接显示，就自己点开看。\n⏰ 链接只有1小时有效期，自己看着办。"
                    original_msg.reply(success_reply).send()

            except Exception as e:
                logging.error(f"图片生成失败: {e}")
                error_reply = f"图片生成失败：{str(e)}\n\n原始描述：{prompt}"
                original_msg.reply(error_reply).send()

        except Exception as e:
            logging.error(f"异步图片生成过程失败: {e}")
            error_reply = f"图片生成过程中发生错误：{str(e)}"
            original_msg.reply(error_reply).send()

    async def _optimize_prompt(self, prompt: str, user_id: str, skip_optimization: bool = False, size: str = "1024x1024") -> str:
        """
        使用聊天机器人优化提示词，将中文描述转换为英文，并进行优化。

        Args:
            prompt: 原始提示词
            user_id: 用户ID
            skip_optimization: 是否跳过优化，直接使用原始提示词
            size: 图片尺寸，如 "1024x1024"

        Returns:
            优化后的提示词
        """
        # 如果用户选择跳过优化，直接返回原始提示词
        if skip_optimization:
            logging.info(f"用户选择跳过提示词优化，使用原始提示词: {prompt}")
            return prompt

        max_retries = len(self.chatbot.api_manager.api_configs)  # 最多尝试所有可用API
        attempted_apis = set()

        for attempt in range(max_retries):
            try:
                # 获取当前API信息
                current_api_info = self.chatbot.api_manager.get_current_api_info()
                current_api_name = current_api_info.get('name', 'unknown')

                # 跳过已经尝试过的API
                if current_api_name in attempted_apis:
                    continue

                attempted_apis.add(current_api_name)

                # 根据尺寸生成不同的布局建议
                layout_suggestions = {
                    "1024x1024": "正方形构图，适合居中对称布局、头像特写或平衡的视觉元素分布",
                    "768x1024": "竖版构图，适合纵向布局、人物全身像、肖像照或垂直方向的视觉引导",
                    "720x1440": "竖版长图构图，适合瀑布流布局、多元素垂直排列或纵向场景展示",
                    "720x1280": "竖版海报构图，适合海报风格布局、杂志封面设计或产品展示布局"
                }

                # 获取当前尺寸的布局建议，如果找不到则使用默认建议
                current_layout = layout_suggestions.get(size, "平衡的视觉构图，适合主体居中或对称分布")

                # 构建优化指令，包含尺寸特定的布局建议
                optimize_instruction = f"请将以下中文图片描述翻译成英文，并优化为适合AI图片生成的详细英文提示词。要求：\n1. 翻译成专业、详细的英文描述\n2. 添加视觉细节和艺术风格建议\n3. 针对{size}尺寸，采用{current_layout}\n4. 保持原意，但让描述更丰富、更适合生成高质量图片\n\n原始描述：{prompt}\n\n请直接返回优化后的英文提示词，不要添加任何解释。"

                logging.info(f"尝试使用API {current_api_name} 优化提示词")

                # 调用聊天机器人获取优化结果
                optimized_prompt = await self.chatbot.get_response(user_id, optimize_instruction)

                # 检查是否收到错误消息
                error_indicators = [
                    "抱歉，服务暂时不可用，请稍后再试。",
                    "抱歉，我暂时无法给出回复，请稍后再试。",
                    "抱歉，当前请求过于频繁，请稍后再试。",
                    "抱歉，我在思考时遇到了一些麻烦，请稍后再试。",
                    "Request timed out",
                    "API错误",
                    "网络请求失败"
                ]

                is_error_response = any(indicator in optimized_prompt for indicator in error_indicators)

                if is_error_response:
                    logging.warning(f"API {current_api_name} 返回错误响应: {optimized_prompt}")
                    # 记录API调用失败，这会触发切换到下一个API
                    self.chatbot.api_manager.record_api_call(False, current_api_name)
                    continue

                if not optimized_prompt or not optimized_prompt.strip():
                    logging.warning(f"API {current_api_name} 返回空结果")
                    self.chatbot.api_manager.record_api_call(False, current_api_name)
                    continue

                # 清理响应，移除可能的引号
                optimized_prompt = optimized_prompt.strip().strip('"').strip("'")

                # 验证优化结果不是错误消息
                if len(optimized_prompt) < 10 or "抱歉" in optimized_prompt or "error" in optimized_prompt.lower():
                    logging.warning(f"API {current_api_name} 返回可疑结果: {optimized_prompt}")
                    self.chatbot.api_manager.record_api_call(False, current_api_name)
                    continue

                # 记录成功的API调用
                self.chatbot.api_manager.record_api_call(True, current_api_name)

                logging.info(f"提示词优化成功: '{prompt}' -> '{optimized_prompt}' (使用API: {current_api_name})")
                return optimized_prompt

            except Exception as e:
                logging.error(f"API {current_api_name} 提示词优化异常: {e}")
                # 记录API调用失败，这会触发切换到下一个API
                current_api_info = self.chatbot.api_manager.get_current_api_info()
                current_api_name = current_api_info.get('name', 'unknown')
                self.chatbot.api_manager.record_api_call(False, current_api_name)
                continue

        # 如果所有API都失败了，使用原始提示词
        logging.warning(f"所有API都失败，使用原始提示词: {prompt}")
        return prompt

    async def _download_image(self, image_url: str) -> Tuple[str, str]:
        """
        下载图片到本地临时文件。

        Args:
            image_url: 图片URL

        Returns:
            元组 (临时文件路径, 文件扩展名)
        """
        try:
            # 确保临时目录存在
            os.makedirs(TEMP_UPLOAD_DIR, exist_ok=True)

            # 生成唯一的临时文件名
            file_id = str(uuid.uuid4())
            parsed_url = urlparse(image_url)

            # 从URL中获取文件扩展名
            if '.' in parsed_url.path:
                file_ext = os.path.splitext(parsed_url.path)[1].lower()
                if file_ext not in SUPPORTED_IMAGE_FORMATS:
                    file_ext = '.jpg'  # 默认使用jpg格式
            else:
                file_ext = '.jpg'

            temp_file_path = os.path.join(TEMP_UPLOAD_DIR, f"{file_id}{file_ext}")

            # 下载图片
            logging.info(f"开始下载图片: {image_url}")
            loop = asyncio.get_event_loop()

            response = await loop.run_in_executor(
                None,
                lambda: requests.get(image_url, timeout=30.0, stream=True)
            )

            response.raise_for_status()

            # 检查文件大小
            content_length = response.headers.get('content-length')
            if content_length and int(content_length) > MAX_UPLOAD_SIZE:
                raise Exception(f"图片文件过大: {int(content_length)} 字节，最大允许: {MAX_UPLOAD_SIZE} 字节")

            # 保存图片到临时文件
            async with aiofiles.open(temp_file_path, 'wb') as temp_file:
                # 使用同步方式读取响应内容，然后异步写入文件
                loop = asyncio.get_event_loop()
                image_content = await loop.run_in_executor(
                    None,
                    lambda: response.content
                )

                # 将内容转换为字节并写入文件
                if isinstance(image_content, bytes):
                    await temp_file.write(image_content)
                else:
                    # 如果是迭代器，逐块读取
                    for chunk in image_content:
                        await temp_file.write(chunk)

            # 验证图片格式
            try:
                with Image.open(temp_file_path) as img:
                    img.verify()
            except Exception as e:
                logging.warning(f"图片格式验证失败: {e}，尝试修复...")
                # 尝试修复图片
                try:
                    with Image.open(temp_file_path) as img:
                        # 转换为RGB格式（如果需要）
                        if img.mode != 'RGB':
                            img = img.convert('RGB')
                        # 保存修复后的图片
                        img.save(temp_file_path, 'JPEG')
                        file_ext = '.jpg'
                except Exception as repair_error:
                    logging.error(f"图片修复失败: {repair_error}")
                    raise Exception(f"无效的图片格式: {repair_error}")

            logging.info(f"图片下载完成: {temp_file_path}")
            return temp_file_path, file_ext

        except Exception as e:
            logging.error(f"图片下载失败: {e}")
            raise Exception(f"下载图片失败: {str(e)}")
        
    async def _discover_upload_service(self) -> str:
        """
        使用 XEP-0030 服务发现来查找 HTTP 文件上传组件地址。
        此版本经过重写，逻辑更健壮，能兼容不同服务器配置。
        """
        # 策略1：首先直接检查主服务器JID本身是否提供上传服务
        logging.info(f"开始服务发现：正在检查主服务器 {self.boundjid.host}...")
        try:
            info = await self['xep_0030'].get_info(jid=self.boundjid.host)
            # 正确且安全地访问 features 集合
            if 'urn:xmpp:http:upload:0' in info['disco_info']['features']:
                logging.info(f"服务发现成功：主服务器 {self.boundjid.host} 直接支持文件上传。")
                return self.boundjid.host
        except (IqError, IqTimeout):
            logging.warning(f"主服务器 {self.boundjid.host} 未响应功能查询，将继续查找其他组件。")

        # 策略2：如果主服务器不支持，再查询其下的服务组件列表
        logging.info(f"主服务器不支持，正在查询 {self.boundjid.host} 的服务组件列表...")
        try:
            items_stanza = await self['xep_0030'].get_items(jid=self.boundjid.host)
            # 正确且安全的迭代方式，直接遍历 stanza 中的 'disco_items'
            # 这可以避免 TypeError
            discovered_items = items_stanza['disco_items']
            if not discovered_items:
                logging.warning(f"服务器 {self.boundjid.host} 没有报告任何外部服务组件。")

            for item in discovered_items:
                item_jid = item['jid']
                logging.debug(f"正在检查服务组件: {item_jid}")
                try:
                    info = await self['xep_0030'].get_info(jid=item_jid)
                    if 'urn:xmpp:http:upload:0' in info['disco_info']['features']:
                        logging.info(f"服务发现成功：找到文件上传服务组件 {item_jid}")
                        return str(item_jid)
                except (IqError, IqTimeout):
                    logging.warning(f"服务组件 {item_jid} 未响应查询，跳过。")
                    continue
            
            logging.error("服务发现失败：未能找到任何支持文件上传的服务。请检查服务器配置。")
            raise Exception("服务器上未找到文件上传服务。")

        except (IqError, IqTimeout) as e:
            logging.error(f"查询服务组件列表失败 (XMPP通信错误): {e}")
            raise Exception("查询服务器组件列表失败。")


    async def _upload_to_xmpp(self, file_path: str, file_name: str = None, user_jid: str = None) -> str:
        """
        通过XMPP上传文件到服务器。
        此版本集成了经过重写的、健壮的服务发现逻辑。
        """
        try:
            if not self.upload_service_jid:
                self.upload_service_jid = await self._discover_upload_service()
            
            if not self.upload_service_jid:
                raise Exception("无法确定文件上传服务地址。")

            if not file_name:
                file_name = os.path.basename(file_path)

            if not os.path.exists(file_path):
                raise FileNotFoundError(f"文件不存在: {file_path}")

            file_size = os.path.getsize(file_path)
            content_type = self._get_content_type(file_path)

            if file_size == 0:
                raise ValueError("文件大小为0，无法上传。")
            if file_size > MAX_UPLOAD_SIZE:
                raise ValueError(f"文件过大: {file_size} 字节，最大允许: {MAX_UPLOAD_SIZE} 字节")

            logging.info(f"准备上传文件: {file_name}, 大小: {file_size}, 类型: {content_type}")

            # 步骤 1: 请求上传插槽
            try:
                logging.info(f"向已发现的服务 {self.upload_service_jid} 请求上传插槽...")
                slot = await self['xep_0363'].request_slot(
                    self.upload_service_jid,
                    filename=file_name,
                    size=file_size,
                    content_type=content_type,
                    timeout=UPLOAD_TIMEOUT
                )
                
                # 健壮地处理上传插槽返回数据
                put_url = None
                get_url = None

                logging.debug(f"收到上传插槽原始数据类型: {type(slot)}")
                logging.debug(f"收到上传插槽原始数据内容: {slot}")

                # 方法1: 尝试作为字典处理（标准slixmpp格式）
                if isinstance(slot, dict):
                    logging.debug("尝试字典方式解析插槽...")
                    if 'put' in slot and isinstance(slot['put'], dict) and 'url' in slot['put']:
                        put_url = slot['put']['url']
                    elif 'put' in slot and isinstance(slot['put'], str):
                        put_url = slot['put']

                    if 'get' in slot and isinstance(slot['get'], dict) and 'url' in slot['get']:
                        get_url = slot['get']['url']
                    elif 'get' in slot and isinstance(slot['get'], str):
                        get_url = slot['get']

                # 方法2: 尝试作为XML元素对象处理（某些slixmpp版本的格式）
                if not put_url or not get_url:
                    logging.debug("尝试XML元素对象方式解析插槽...")
                    try:
                        # 尝试访问XML元素的文本内容或属性
                        if hasattr(slot, 'xml'):
                            slot_xml = slot.xml
                        elif hasattr(slot, '__dict__'):
                            slot_xml = slot
                        else:
                            slot_xml = slot

                        # 查找所有的URL属性
                        import xml.etree.ElementTree as ET

                        # 如果slot是字符串，尝试解析为XML
                        if isinstance(slot_xml, str):
                            try:
                                root = ET.fromstring(slot_xml)
                                get_elem = root.find('.//{urn:xmpp:http:upload:0}get')
                                put_elem = root.find('.//{urn:xmpp:http:upload:0}put')

                                if get_elem is not None and 'url' in get_elem.attrib:
                                    get_url = get_elem.attrib['url']
                                if put_elem is not None and 'url' in put_elem.attrib:
                                    put_url = put_elem.attrib['url']
                            except ET.ParseError as e:
                                logging.debug(f"XML解析失败: {e}")
                    except Exception as e:
                        logging.debug(f"XML元素解析尝试失败: {e}")

                # 方法3: 尝试直接访问slot对象的属性
                if not put_url or not get_url:
                    logging.debug("尝试对象属性方式解析插槽...")
                    try:
                        if hasattr(slot, 'put') and hasattr(slot.put, 'url'):
                            put_url = slot.put.url
                        if hasattr(slot, 'get') and hasattr(slot.get, 'url'):
                            get_url = slot.get.url
                    except Exception as e:
                        logging.debug(f"对象属性访问失败: {e}")

                # 方法4: 尝试查找slot中的任何URL字符串
                if not put_url or not get_url:
                    logging.debug("尝试查找URL字符串...")
                    try:
                        slot_str = str(slot)
                        import re
                        urls = re.findall(r'https?://[^\s<>"\']+', slot_str)
                        if urls:
                            # 假设第一个是get URL，第二个是put URL
                            if len(urls) >= 2:
                                get_url = urls[0]
                                put_url = urls[1]
                            elif len(urls) == 1:
                                get_url = urls[0]
                                put_url = urls[0]
                    except Exception as e:
                        logging.debug(f"URL字符串查找失败: {e}")

                # 方法5: 如果slot本身就是URL字符串
                if not put_url and isinstance(slot, str):
                    put_url = slot
                    get_url = slot

                # 最终验证
                if not put_url or not get_url:
                    logging.error(f"无法从上传插槽中提取URL，所有解析方法都失败了")
                    logging.error(f"插槽数据类型: {type(slot)}")
                    logging.error(f"插槽数据内容: {slot}")
                    raise Exception("服务器返回的上传插槽格式不正确，无法解析PUT和GET URL")
                
                logging.info(f"成功获取上传插槽. PUT URL: {put_url[:100]}..., GET URL: {get_url[:100]}...")

            except (IqError, IqTimeout) as e:
                logging.error(f"请求上传插槽失败 (XMPP通信错误): {e}")
                self.upload_service_jid = None 
                raise Exception("无法从服务器获取上传许可。")

            # 步骤 2: 执行 HTTP PUT 上传
            try:
                async with aiofiles.open(file_path, 'rb') as f:
                    file_content = await f.read()

                logging.info(f"正在将 {len(file_content)} 字节的数据上传到 PUT URL...")
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(
                    None,
                    lambda: requests.put(
                        put_url,
                        data=file_content,
                        headers={'Content-Type': content_type},
                        timeout=UPLOAD_TIMEOUT
                    )
                )
                response.raise_for_status()
                logging.info(f"文件已成功上传, HTTP 状态码: {response.status_code}")
                return get_url

            except requests.exceptions.RequestException as e:
                logging.error(f"HTTP PUT上传失败: {e}")
                raise Exception(f"文件上传至服务器时网络错误: {e}")

        except Exception as e:
            logging.error(f"XMPP文件上传全过程失败: {e}")
            raise Exception(f"文件上传失败: {str(e)}")
    def _get_content_type(self, file_path: str) -> str:
        """
        根据文件扩展名获取MIME类型。

        Args:
            file_path: 文件路径

        Returns:
            MIME类型字符串
        """
        file_ext = os.path.splitext(file_path)[1].lower()

        mime_types = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.webp': 'image/webp'
        }

        return mime_types.get(file_ext, 'image/jpeg')

    async def _cleanup_temp_file(self, file_path: str):
        """
        清理临时文件。

        Args:
            file_path: 临时文件路径
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logging.debug(f"临时文件已清理: {file_path}")
        except Exception as e:
            logging.warning(f"清理临时文件失败: {e}")

    async def _generate_image(self, prompt: str, size: str, custom_params: dict = None) -> str:
        """
        调用硅基流动API生成图片。

        Args:
            prompt: 图片描述提示词
            size: 图片尺寸
            custom_params: 用户自定义参数

        Returns:
            图片URL
        """
        try:
            # 获取启用的图片生成API配置
            api_config = None
            for config in IMAGE_GENERATION_CONFIGS:
                if config.get("enabled", True):
                    api_config = config
                    break

            if not api_config:
                raise Exception("未找到启用的图片生成API配置")

            # 准备基础参数
            payload = {
                "model": api_config["model"],
                "prompt": prompt,
                "image_size": size
            }

            # 使用用户自定义参数覆盖默认参数
            if custom_params:
                payload.update(custom_params)

            # 确保使用默认参数作为后备
            for key, default_value in IMAGE_GENERATION_DEFAULTS.items():
                if key not in payload:
                    payload[key] = default_value

            headers = {
                'Authorization': f'Bearer {api_config["api_key"]}',
                'Content-Type': 'application/json'
            }

            api_url = f"{api_config['base_url']}/images/generations"

            logging.info(f"调用图片生成API: {api_url}")
            logging.debug(f"请求数据: {payload}")

            # 发送请求
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: requests.post(
                    api_url,
                    headers=headers,
                    json=payload,
                    timeout=60.0
                )
            )

            # 检查响应状态
            response.raise_for_status()

            # 解析响应
            result = response.json()

            # 提取图片URL
            if 'images' in result and len(result['images']) > 0:
                image_url = result['images'][0]['url']
                if image_url:
                    return image_url
                else:
                    raise Exception("API返回的图片URL为空")
            else:
                raise Exception(f"API响应格式错误: {result}")

        except requests.exceptions.RequestException as e:
            logging.error(f"图片生成API请求失败: {e}")
            if hasattr(e, 'response') and e.response:
                try:
                    error_data = e.response.json()
                    raise Exception(f"API错误: {error_data.get('message', str(e))}")
                except:
                    raise Exception(f"API请求失败: {str(e)}")
            else:
                raise Exception(f"网络请求失败: {str(e)}")
        except json.JSONDecodeError as e:
            logging.error(f"图片生成API响应解析失败: {e}")
            raise Exception(f"响应格式错误: {str(e)}")
        except KeyError as e:
            logging.error(f"图片生成API响应格式错误: {e}")
            raise Exception(f"响应数据不完整: {str(e)}")
        except Exception as e:
            logging.error(f"图片生成未知错误: {e}")
            raise Exception(f"图片生成失败: {str(e)}")

    async def handle_dify_list(self, msg):
        """
        列出所有可用的Dify工作流。

        Args:
            msg: 消息对象
        """
        try:
            if not DIFY_WORKFLOWS:
                reply_text = "当前没有配置任何Dify工作流。"
                msg.reply(reply_text).send()
                return

            reply_text = "可用Dify工作流：\n"
            for i, (workflow_name, workflow_config) in enumerate(DIFY_WORKFLOWS.items(), 1):
                reply_text += f"{i}. {workflow_name} - {workflow_config.get('description', '无描述')}\n"

            reply_text += "\n使用方法：/dify <工作流名称> [参数覆盖] [用户查询]\n"
            reply_text += "例如：/dify 每日热点 result_num=10 今天有什么新闻"

            msg.reply(reply_text).send()

        except Exception as e:
            logging.error(f"列出Dify工作流失败: {e}")
            msg.reply("抱歉，获取工作流列表时遇到了问题。").send()

    async def handle_dify_command(self, msg):
        """
        处理Dify API指令，支持工作流名称识别、参数覆盖和用户查询传递。

        Args:
            msg: 消息对象
        """
        try:
            user_id = str(msg['from']).split('/')[0]
            command_content = msg['body'][6:].strip()  # 移除 "/dify " 前缀

            if not command_content:
                reply_text = "Dify指令格式错误。\n\n可用格式：\n/dify list - 列出工作流\n/dify <工作流名称> [参数覆盖] [用户查询内容]\n例如：/dify 每日热点 result_num=10 今天有什么新闻"
                msg.reply(reply_text).send()
                return

            # 解析工作流名称、参数和用户查询
            parts = command_content.split()
            if not parts:
                reply_text = "Dify指令格式错误。请指定工作流名称。"
                msg.reply(reply_text).send()
                return

            workflow_name = parts[0]

            # 检查工作流是否存在
            if workflow_name not in DIFY_WORKFLOWS:
                available_workflows = "\n".join(DIFY_WORKFLOWS.keys())
                reply_text = f"工作流 '{workflow_name}' 不存在。\n\n可用工作流：\n{available_workflows}\n\n发送 /dify list 查看详细信息。"
                msg.reply(reply_text).send()
                return

            # 获取工作流配置
            workflow_config = DIFY_WORKFLOWS[workflow_name]

            # 解析参数覆盖和用户查询
            custom_inputs = workflow_config['default_inputs'].copy()
            custom_params = {}
            user_query = None

            i = 1
            while i < len(parts):
                part = parts[i]

                # 检查是否是参数格式 (key=value)
                if '=' in part and not user_query:
                    key, value = part.split('=', 1)
                    try:
                        # 尝试转换为数字类型
                        if value.isdigit():
                            custom_inputs[key] = int(value)
                        elif value.replace('.', '', 1).isdigit():
                            custom_inputs[key] = float(value)
                        else:
                            custom_inputs[key] = value
                        custom_params[key] = value
                    except Exception as e:
                        logging.warning(f"参数解析失败 {key}={value}: {e}")
                else:
                    # 认为是用户查询内容的开始
                    user_query = ' '.join(parts[i:])
                    break

                i += 1

            # 如果没有提供用户查询，给出一个默认查询
            if not user_query:
                user_query = f"执行工作流：{workflow_name}"

            # 发送开始执行的提示
            params_str = f" {custom_params}" if custom_params else ""
            query_preview = f" 查询：{user_query[:50]}{'...' if len(user_query) > 50 else ''}"
            reply_text = f"正在执行工作流：{workflow_name}{params_str}{query_preview}..."
            msg.reply(reply_text).send()

            logging.info(f"开始执行Dify工作流: {workflow_name} with params: {custom_params}, query: {user_query}")

            # 启动Dify工作流（异步执行，不等待结果）
            try:
                # 创建异步任务执行工作流，传递用户查询
                asyncio.create_task(self.execute_dify_workflow_async(workflow_name, custom_inputs, user_query, msg))

                # 立即回复确认信息
                reply_text = f"已启动工作流：{workflow_name}\n\n工作流正在后台执行，可能需要一些时间完成。您可以继续与其他指令互动。"
                msg.reply(reply_text).send()
                logging.info(f"Dify工作流启动成功: {workflow_name}")

            except Exception as e:
                logging.error(f"Dify工作流启动失败: {e}")
                error_reply = f"抱歉，启动工作流 '{workflow_name}' 时遇到了问题：{str(e)}"
                msg.reply(error_reply).send()

        except Exception as e:
            logging.error(f"处理Dify指令时出错: {e}")
            msg.reply("抱歉，处理指令时遇到了问题。").send()

    async def call_dify_api(self, workflow_name: str, inputs: dict, user_query: str = None) -> str:
        """
        调用指定的Dify工作流API。

        Args:
            workflow_name: 工作流名称
            inputs: 输入参数
            user_query: 用户查询内容，如果为None则使用默认查询

        Returns:
            API响应内容
        """
        try:
            # 获取工作流配置
            workflow_config = DIFY_WORKFLOWS[workflow_name]

            # 准备请求数据
            query_text = user_query if user_query else f"执行工作流：{workflow_name}"
            payload = {
                "inputs": inputs,
                "query": query_text,  # 使用用户提供的查询或默认查询
                "response_mode": "blocking",  # 使用阻塞模式以便获取完整响应
                "conversation_id": "",
                "user": "xmpp_bot"
            }

            headers = {
                'Authorization': f'Bearer {workflow_config["api_key"]}',
                'Content-Type': 'application/json'
            }

            api_url = workflow_config['api_url']
            logging.info(f"调用Dify工作流: {workflow_name} -> {api_url}")
            logging.debug(f"请求数据: {payload}")

            # 发送请求（同步调用）
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: requests.post(
                    api_url,
                    headers=headers,
                    json=payload,
                    timeout=30.0
                )
            )

            # 检查响应状态
            response.raise_for_status()

            # 解析响应
            result = response.json()

            # 提取回答内容
            if 'answer' in result:
                return result['answer']
            elif 'data' in result and 'answer' in result['data']:
                return result['data']['answer']
            else:
                logging.warning(f"未知的Dify响应格式: {result}")
                return f"收到响应但格式未知: {str(result)[:500]}"

        except requests.exceptions.RequestException as e:
            logging.error(f"Dify API请求失败: {e}")
            raise Exception(f"网络请求失败: {str(e)}")
        except json.JSONDecodeError as e:
            logging.error(f"Dify API响应解析失败: {e}")
            raise Exception(f"响应格式错误: {str(e)}")
        except KeyError as e:
            logging.error(f"工作流配置错误: {e}")
            raise Exception(f"工作流配置不完整: {str(e)}")
        except Exception as e:
            logging.error(f"Dify API调用未知错误: {e}")
            raise Exception(f"API调用失败: {str(e)}")
        
    def _execute_dify_sync(self, api_url: str, headers: dict, payload: dict) -> str:
        """
        一个完全同步的方法，用于在后台线程中执行Dify工作流。
        它包含了所有阻塞的网络请求和流式数据处理。
        """
        try:
            logging.info(f"后台线程开始请求Dify工作流: {api_url}")
            # 设置一个非常长的超时时间，以适应长任务
            # 注意：这里的timeout是针对整个请求+响应的，对于流式请求主要是连接和读取的超时
            response = requests.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=7200,  # 设置2小时的超时，根据您的最长任务调整
                stream=True
            )
            response.raise_for_status()

            # 在这个同步方法内部处理所有流式数据
            result_content = ""
            for line in response.iter_lines():
                if line:
                    line_str = line.decode('utf-8')
                    if line_str.startswith('data: '):
                        data = line_str[6:]
                        if data == '[DONE]':
                            break
                        try:
                            chunk = json.loads(data)
                            if 'answer' in chunk:
                                result_content += chunk['answer']
                        except json.JSONDecodeError:
                            logging.warning(f"无法解析Dify流式数据块: {data}")
                            continue
            
            logging.info("后台线程已成功接收并处理完所有Dify流式响应。")
            return result_content

        except requests.exceptions.RequestException as e:
            logging.error(f"后台线程Dify API请求失败: {e}")
            # 抛出异常，让上层await的调用捕获
            raise Exception(f"Dify工作流网络请求失败: {str(e)}")
        except Exception as e:
            logging.error(f"后台线程处理Dify响应时发生未知错误: {e}")
            raise Exception(f"处理Dify响应时出错: {str(e)}")

    async def execute_dify_workflow_async(self, workflow_name: str, inputs: dict, user_query: str, original_msg):
        """
        异步执行Dify工作流。
        此版本将所有阻塞操作委托给后台线程中的_execute_dify_sync方法。
        """
        try:
            logging.info(f"开始调度Dify后台任务: {workflow_name}, query: {user_query}")

            workflow_config = DIFY_WORKFLOWS[workflow_name]
            payload = {
                "inputs": inputs,
                "query": user_query,
                "response_mode": "streaming",
                "conversation_id": "",
                "user": f"xmpp_{original_msg['from']}"
            }
            headers = {
                'Authorization': f'Bearer {workflow_config["api_key"]}',
                'Content-Type': 'application/json'
            }
            api_url = workflow_config['api_url']

            # 将新创建的、完全同步的 _execute_dify_sync 方法
            # 放到后台线程池中执行。
            loop = asyncio.get_event_loop()
            result_content = await loop.run_in_executor(
                None,  # 使用默认的线程池
                self._execute_dify_sync,  # 要执行的同步函数
                api_url, headers, payload  # 传递给该函数的参数
            )

            # 当上面的await执行完毕时，意味着后台线程已经完成了所有工作
            logging.info(f"Dify后台任务 '{workflow_name}' 执行完成，准备发送结果。")

            # 发送执行结果
            if result_content.strip():
                if len(result_content) > 4000:
                    result_content = result_content[:4000] + "\n...(结果过长，已截断)"
                success_reply = f"工作流 '{workflow_name}' 执行完成：\n\n{result_content}"
            else:
                success_reply = f"工作流 '{workflow_name}' 执行完成，但未获得响应内容。"

            original_msg.reply(success_reply).send()
            logging.info(f"Dify工作流执行结果已发送: {workflow_name}")

        except Exception as e:
            logging.error(f"异步执行Dify工作流失败: {e}")
            error_reply = f"工作流 '{workflow_name}' 执行失败：{str(e)}"
            original_msg.reply(error_reply).send()

    async def handle_api_status(self, msg):
        """
        显示API状态信息。

        Args:
            msg: 消息对象
        """
        try:
            # 获取API状态摘要
            api_summary = self.chatbot.get_api_status_summary()

            if not api_summary:
                reply_text = "当前没有配置任何API。"
                msg.reply(reply_text).send()
                return

            reply_text = "OpenAI API状态：\n"
            reply_text += "-" * 30 + "\n"

            for api_name, status in api_summary.items():
                status_icon = "✅" if status["available"] else "❌"
                reply_text += f"{status_icon} {api_name}:\n"
                reply_text += f"   模型: {status['model']}\n"
                reply_text += f"   地址: {status['base_url']}\n"
                reply_text += f"   状态: {'可用' if status['available'] else '不可用'}\n"
                reply_text += f"   成功次数: {status['success_count']}\n"
                reply_text += f"   失败次数: {status['failure_count']}\n"

                if status["available"]:
                    reply_text += "   权重: 高优先级\n"
                else:
                    reply_text += "   权重: 临时禁用\n"

                reply_text += "\n"

            # 显示当前使用的API
            current_api = self.chatbot.api_manager.get_current_api_info()
            if current_api:
                reply_text += "当前使用API：\n"
                reply_text += f"- 名称: {current_api.get('name', '未知')}\n"
                reply_text += f"- 模型: {current_api.get('model', '未知')}\n"
                reply_text += f"- 状态: {'可用' if current_api.get('available') else '不可用'}\n"

            msg.reply(reply_text).send()

        except Exception as e:
            logging.error(f"获取API状态失败: {e}")
            msg.reply("抱歉，获取API状态时遇到了问题。").send()

    async def handle_api_switch(self, msg):
        """
        切换到指定API。

        Args:
            msg: 消息对象
        """
        try:
            command_parts = msg['body'].strip().split(' ', 2)

            if len(command_parts) < 3:
                reply_text = "API切换指令格式错误。\n\n正确格式：/api switch <API名称>\n例如：/api switch primary"
                msg.reply(reply_text).send()
                return

            target_api = command_parts[2].strip()

            # 尝试切换API
            if self.chatbot.switch_api(target_api):
                reply_text = f"已成功切换到API: {target_api}"
                msg.reply(reply_text).send()
                logging.info(f"用户手动切换到API: {target_api}")
            else:
                # 获取可用API列表
                available_apis = self.chatbot.api_manager.get_available_apis()
                if available_apis:
                    apis_list = "\n".join(available_apis)
                    reply_text = f"无法切换到API '{target_api}'。\n\n可用API：\n{apis_list}"
                else:
                    reply_text = f"无法切换到API '{target_api}'，当前没有可用的API。"

                msg.reply(reply_text).send()

        except Exception as e:
            logging.error(f"切换API失败: {e}")
            msg.reply("抱歉，切换API时遇到了问题。").send()

    async def _health_check_loop(self):
        """
        定期执行健康检查的后台任务。
        """
        while True:
            try:
                current_time = time.time()

                # 检查是否需要执行健康检查
                if current_time - self.last_health_check > self.health_check_interval:
                    await self._perform_health_check()
                    self.last_health_check = current_time

                # 等待下次检查
                await asyncio.sleep(60)  # 每分钟检查一次是否需要执行健康检查

            except asyncio.CancelledError:
                logging.info("健康检查任务被取消")
                break
            except Exception as e:
                logging.error(f"健康检查循环出错: {e}")
                await asyncio.sleep(60)  # 出错后等待1分钟再试

    async def _perform_health_check(self):
        """
        执行健康检查。
        """
        try:
            # 检查聊天机器人健康状态
            chatbot_status = await self.chatbot.health_check()

            # 检查XMPP连接状态（使用更兼容的方式）
            try:
                xmpp_connected = self.is_connected() if hasattr(self, 'is_connected') else False
                xmpp_status = "正常" if xmpp_connected else "断开"
            except:
                xmpp_status = "未知"

            # 记录健康状态
            logging.info(f"健康检查 - XMPP状态: {xmpp_status}, 会话数量: {chatbot_status['total_sessions']}, API状态: {chatbot_status['api_status']}")

            # 如果发现问题，可以在这里添加警报逻辑

        except Exception as e:
            logging.error(f"健康检查失败: {e}")

    def _send_image_message(self, original_msg, image_uri: str):
        """
        单独发送图片消息，让XMPP客户端直接显示图片。

        Args:
            original_msg: 原始消息对象
            image_uri: 图片的XMPP URI
        """
        try:
            # 创建新的消息对象用于发送图片
            image_msg = original_msg.reply()

            # 使用OOB (Out of Band Data) 格式发送图片
            # 这样客户端就能识别并直接显示图片
            oob_data = {
                'url': image_uri,
                'desc': 'AI生成的图片'
            }

            # 通过插件发送OOB消息
            image_msg['oob']['url'] = image_uri
            image_msg['oob']['desc'] = 'AI生成的图片'

            image_msg.send()
            logging.info(f"图片消息已发送: {image_uri}")

        except Exception as e:
            logging.error(f"发送图片消息失败: {e}")
            # 如果OOB发送失败，回退到发送文本消息
            try:
                fallback_msg = original_msg.reply(f"🖼️ [图片] {image_uri}").send()
                logging.info(f"已发送图片链接作为备选方案: {image_uri}")
            except Exception as fallback_error:
                logging.error(f"发送备选图片消息也失败了: {fallback_error}")

    def get_status_info(self) -> dict:
        """
        获取机器人状态信息。

        Returns:
            包含状态信息的字典。
        """
        # 检查连接状态。最可靠的方式是检查底层的 transport 对象是否存在且没有关闭。
        # 这直接反映了TCP连接的真实状态，不受上层事件状态影响。
        try:
            connected = self.transport is not None and not self.transport.is_closing()
        except Exception:
            connected = False

        # 获取系统资源使用情况
        process = psutil.Process(os.getpid())
        mem_info = process.memory_info()
        mem_usage_mb = mem_info.rss / (1024 * 1024)  # RSS in MB
        cpu_usage = process.cpu_percent(interval=0.1) # 采样0.1秒

        return {
            "xmpp_connected": connected,
            "xmpp_jid": str(self.boundjid) if self.boundjid else None,
            "reconnect_attempts": self.reconnect_attempts,
            "last_health_check": self.last_health_check,
            "chatbot_sessions": len(self.chatbot.sessions),
            "uptime": time.time() - getattr(self, '_start_time', time.time()),
            "message_stats": self.message_stats.copy(),
            "queue_size": self.message_queue.qsize(),
            "processing_count": len(self.processing_messages),
            "memory_usage": mem_usage_mb,
            "cpu_usage": cpu_usage,
        }

    async def handle_holiday_command(self, msg):
        """
        处理节日管理指令

        指令格式：
        /holiday list - 查看我的节日
        /holiday add <名称> <类型> <月份> <日期> [提前提醒天数] - 添加节日
        /holiday remove <名称> - 删除节日
        /holiday help - 查看帮助
        """

        try:
            user_jid = str(msg['from']).split('/')[0]
            command_parts = msg['body'].strip().split()

            if len(command_parts) < 2:
                reply_text = self._get_holiday_help_text()
                msg.reply(reply_text).send()
                return

            subcommand = command_parts[1]
            user_holiday_manager = UserHolidayManager()

            if subcommand == "list":
                await self._handle_holiday_list(msg, user_jid, user_holiday_manager)

            elif subcommand == "add":
                await self._handle_holiday_add(msg, user_jid, command_parts, user_holiday_manager)

            elif subcommand == "remove":
                await self._handle_holiday_remove(msg, user_jid, command_parts, user_holiday_manager)

            elif subcommand == "help":
                reply_text = self._get_holiday_help_text()
                msg.reply(reply_text).send()

            else:
                reply_text = f"未知的节日指令: {subcommand}\n\n{self._get_holiday_help_text()}"
                msg.reply(reply_text).send()

        except Exception as e:
            logging.error(f"处理节日指令失败: {e}")
            msg.reply("抱歉，处理节日指令时遇到了问题。").send()

    def _get_holiday_help_text(self) -> str:
        """获取节日管理帮助文本"""
        return """🎉 节日管理指令帮助

/holiday list - 查看我的节日列表
/holiday add <名称> <类型> <月份> <日期> [提醒天数] - 添加节日
/holiday remove <名称> - 删除节日
/holiday help - 查看此帮助

添加节日示例：
/holiday add 我的生日 lunar 4 1 7,3,1
/holiday add 恋爱纪念日 solar 1 1 3,1
/holiday add 朋友生日 solar 3 15

类型说明：
• solar - 公历节日
• lunar - 农历节日

提醒天数：
• 可选参数，默认为 7,3,1 天
• 用逗号分隔多个提醒时间"""

    async def _handle_holiday_list(self, msg, user_jid: str, user_holiday_manager: UserHolidayManager):
        """处理节日列表查询"""
        try:
            user_holidays = user_holiday_manager.get_user_holidays(user_jid)

            if not user_holidays:
                reply_text = "您还没有配置任何个人节日。\n使用 /holiday add 添加节日。"
            else:
                reply_text = f"您的个人节日 ({len(user_holidays)} 个)：\n"
                reply_text += "-" * 30 + "\n"

                for name, config in user_holidays.items():
                    holiday_type = "农历" if config["type"] == "lunar" else "公历"
                    remind_days = ",".join(map(str, config.get("remind_days", [])))
                    greeting_time = config.get("greeting_time", "09:00")
                    reminder_time = config.get("reminder_time", "20:00")

                    reply_text += f"📅 {name}\n"
                    reply_text += f"   类型: {holiday_type}\n"
                    reply_text += f"   日期: {config['month']}/{config['day']}\n"
                    reply_text += f"   提醒: 提前 {remind_days} 天\n"
                    reply_text += f"   祝福时间: {greeting_time}\n"
                    reply_text += f"   提醒时间: {reminder_time}\n\n"

            msg.reply(reply_text).send()
        except Exception as e:
            logging.error(f"获取节日列表失败: {e}")
            msg.reply("获取节日列表失败，请稍后重试。").send()

    async def _handle_holiday_add(self, msg, user_jid: str, command_parts: List[str], user_holiday_manager: UserHolidayManager):
        """处理节日添加"""
        try:
            if len(command_parts) < 5:
                reply_text = "添加节日格式错误。\n正确格式：/holiday add <名称> <类型> <月份> <日期> [提醒天数]\n示例：/holiday add 我的生日 lunar 1 1 7,3,1"
                msg.reply(reply_text).send()
                return

            holiday_name = command_parts[2]
            holiday_type = command_parts[3]
            month = int(command_parts[4])
            day = int(command_parts[5])

            # 解析提醒天数（可选参数）
            remind_days = [7, 3, 1]  # 默认值
            if len(command_parts) >= 7:
                try:
                    remind_days = [int(d.strip()) for d in command_parts[6].split(',')]
                except ValueError:
                    reply_text = "提醒天数格式错误，应为逗号分隔的数字，如：7,3,1"
                    msg.reply(reply_text).send()
                    return

            # 验证参数
            if holiday_type not in ["solar", "lunar"]:
                reply_text = "类型必须是 'solar' (公历) 或 'lunar' (农历)"
                msg.reply(reply_text).send()
                return

            if not (1 <= month <= 12):
                reply_text = "月份必须在 1-12 之间"
                msg.reply(reply_text).send()
                return

            if not (1 <= day <= 31):
                reply_text = "日期必须在 1-31 之间"
                msg.reply(reply_text).send()
                return

            # 检查节日是否已存在
            current_holidays = user_holiday_manager.get_user_holidays(user_jid)
            if holiday_name in current_holidays:
                reply_text = f"节日 '{holiday_name}' 已存在。如需修改，请先删除再添加。"
                msg.reply(reply_text).send()
                return

            # 创建节日配置
            holiday_config = {
                "type": holiday_type,
                "month": month,
                "day": day,
                "remind_days": remind_days,
                "greeting_time": "09:00",
                "reminder_time": "20:00",
                "greeting_template": "personal",
                "reminder_template": "personal"
            }

            # 添加节日
            user_holiday_manager.add_user_holiday(user_jid, holiday_name, holiday_config)

            reply_text = f"✅ 成功添加节日：{holiday_name}\n" \
                        f"类型：{'农历' if holiday_type == 'lunar' else '公历'}\n" \
                        f"日期：{month}/{day}\n" \
                        f"提醒：提前 {','.join(map(str, remind_days))} 天"
            msg.reply(reply_text).send()

            logging.info(f"用户 {user_jid} 添加节日成功: {holiday_name}")

        except ValueError as e:
            reply_text = f"参数错误：{str(e)}"
            msg.reply(reply_text).send()
        except Exception as e:
            logging.error(f"添加节日失败: {e}")
            msg.reply("添加节日失败，请稍后重试。").send()

    async def _handle_holiday_remove(self, msg, user_jid: str, command_parts: List[str], user_holiday_manager: UserHolidayManager):
        """处理节日删除"""
        try:
            if len(command_parts) < 3:
                reply_text = "删除节日格式：/holiday remove <节日名称>"
                msg.reply(reply_text).send()
                return

            holiday_name = command_parts[2]

            # 检查节日是否存在
            current_holidays = user_holiday_manager.get_user_holidays(user_jid)
            if holiday_name not in current_holidays:
                reply_text = f"节日 '{holiday_name}' 不存在。\n使用 /holiday list 查看您的节日列表。"
                msg.reply(reply_text).send()
                return

            # 删除节日
            user_holiday_manager.remove_user_holiday(user_jid, holiday_name)

            reply_text = f"✅ 成功删除节日：{holiday_name}"
            msg.reply(reply_text).send()

            logging.info(f"用户 {user_jid} 删除节日成功: {holiday_name}")

        except Exception as e:
            logging.error(f"删除节日失败: {e}")
            msg.reply("删除节日失败，请稍后重试。").send()

    async def handle_persona_command(self, msg):
        """
        处理角色管理指令

        指令格式：
        /persona list - 查看可用角色
        /persona set <角色名> - 设置个人角色
        /persona current - 查看当前角色
        /persona reset - 重置为默认角色
        /persona help - 查看帮助
        """
        try:
            user_jid = str(msg['from']).split('/')[0]
            command_parts = msg['body'].strip().split()

            if len(command_parts) < 2:
                reply_text = self._get_persona_help_text()
                msg.reply(reply_text).send()
                return

            subcommand = command_parts[1]
            persona_manager = self.persona_manager # 使用注入的实例

            if subcommand == "list":
                await self._handle_persona_list(msg, persona_manager)

            elif subcommand == "set":
                await self._handle_persona_set(msg, user_jid, command_parts, persona_manager)

            elif subcommand == "current":
                await self._handle_persona_current(msg, user_jid, persona_manager)

            elif subcommand == "reset":
                await self._handle_persona_reset(msg, user_jid, persona_manager)

            elif subcommand == "help":
                reply_text = self._get_persona_help_text()
                msg.reply(reply_text).send()

            else:
                reply_text = f"未知的角色指令: {subcommand}\n\n{self._get_persona_help_text()}"
                msg.reply(reply_text).send()

        except Exception as e:
            logging.error(f"处理角色指令失败: {e}")
            msg.reply("抱歉，处理角色指令时遇到了问题。").send()

    def _get_persona_help_text(self) -> str:
        """获取角色管理帮助文本"""
        return """🎭 角色管理指令帮助

/persona list - 查看所有可用角色
/persona set <角色名称> - 设置个人角色
/persona current - 查看当前使用的角色
/persona reset - 重置为默认角色
/persona help - 查看此帮助

使用示例：
/persona list - 查看所有角色
/persona set Makise Kurisu - 切换到牧濑红莉栖角色
/persona set Kato Megumi - 切换到加藤惠角色
/persona current - 查看当前角色
/persona reset - 重置为默认角色

💡 提示：
• 每个用户可以设置专属角色，互不影响
• 切换角色后，新对话将使用新角色设定
• 现有对话记忆会保持不变，但新对话使用新角色"""

    async def _handle_persona_list(self, msg, persona_manager: UserPersonaManager):
        """处理角色列表查询"""
        try:
            all_personas = persona_manager.get_all_personas()

            if not all_personas:
                reply_text = "当前没有配置任何角色。"
            else:
                reply_text = "可用角色列表：\n"
                reply_text += "-" * 30 + "\n"

                for persona in all_personas:
                    default_mark = " (默认)" if persona["is_default"] else ""
                    reply_text += f"🎭 {persona['name']}{default_mark}\n"
                    reply_text += f"   助手名称: {persona['assistant_name']}\n"
                    reply_text += f"   用户称呼: {persona['user_name']}"
                    if persona['user_nickname']:
                        reply_text += f" ({persona['user_nickname']})"
                    reply_text += "\n\n"

                reply_text += "💡 使用 /persona set <角色名> 切换角色"

            msg.reply(reply_text).send()
        except Exception as e:
            logging.error(f"获取角色列表失败: {e}")
            msg.reply("获取角色列表失败，请稍后重试。").send()

    async def _handle_persona_set(self, msg, user_jid: str, command_parts: List[str], persona_manager: UserPersonaManager):
        """处理角色设置"""
        try:
            if len(command_parts) < 3:
                reply_text = "设置角色格式：/persona set <角色名称>\n使用 /persona list 查看可用角色"
                msg.reply(reply_text).send()
                return
    
            # 1. 获取用户输入的完整角色名，并转为小写以便匹配
            input_name = ' '.join(command_parts[2:])
            input_name_lower = input_name.lower()
    
            # 2. 获取所有可用的角色名称
            all_personas = persona_manager.get_all_personas()
            available_names = [p["name"] for p in all_personas]
    
            # 3. 开始多级匹配
            found_persona_name = None
    
            # 优先级1：精确匹配
            if input_name in available_names:
                found_persona_name = input_name
    
            # 优先级2：忽略大小写精确匹配
            if not found_persona_name:
                for name in available_names:
                    if name.lower() == input_name_lower:
                        found_persona_name = name
                        break
    
            # 优先级3：部分匹配（子字符串）
            if not found_persona_name:
                possible_matches = [name for name in available_names if input_name_lower in name.lower()]
                if len(possible_matches) == 1:
                    # 如果只有一个部分匹配结果，则采纳
                    found_persona_name = possible_matches[0]
                elif len(possible_matches) > 1:
                    # 如果有多个匹配结果，提示用户进行选择
                    similar_names = "', '".join(possible_matches)
                    reply_text = f"🤔 找到了多个相似的角色：'{similar_names}'。\n请提供更完整的名称以进行切换。"
                    msg.reply(reply_text).send()
                    return

            # 优先级4：匹配 assistant_name
            if not found_persona_name:
                for persona in all_personas:
                    assistant_name = persona.get('assistant_name', '')
                    if input_name_lower == assistant_name.lower():
                        found_persona_name = persona['name']
                        break
                    elif input_name_lower in assistant_name.lower():
                        possible_matches.append(persona['name'])

                # 处理 assistant_name 匹配结果
                if len(possible_matches) == 1:
                    found_persona_name = possible_matches[0]
                elif len(possible_matches) > 1:
                    # 如果有多个匹配结果，提示用户进行选择
                    similar_names = "', '".join(possible_matches)
                    reply_text = f"🤔 找到了多个相似的角色：'{similar_names}'。\n请提供更完整的名称以进行切换。"
                    msg.reply(reply_text).send()
                    return
    
            # 4. 处理匹配结果
            if found_persona_name:
                # 成功找到唯一角色，执行切换
                if persona_manager.set_user_persona(user_jid, found_persona_name):
                    persona_info = next(p for p in all_personas if p["name"] == found_persona_name)
                    reply_text = f"✅ 角色已切换为：{found_persona_name}\n" \
                               f"助手名称：{persona_info['assistant_name']}\n" \
                               f"用户称呼：{persona_info['user_name']}"
                    if persona_info['user_nickname']:
                        reply_text += f" ({persona_info['user_nickname']})\n\n"
                    else:
                        reply_text += "\n\n"
                    reply_text += "💡 新的对话将使用此角色设定。我已为你切换到新的会话频道，旧角色的记忆已妥善保存。"
                    
                    msg.reply(reply_text).send()
                    logging.info(f"用户 {user_jid} 切换角色成功: {found_persona_name}")
                else:
                    msg.reply("角色切换失败，请稍后重试。").send()
            else:
                # 所有匹配都失败
                reply_text = f"❌ 角色 '{input_name}' 不存在。\n请使用 /persona list 查看所有可用角色。"
                msg.reply(reply_text).send()
        except Exception as e:
            logging.error(f"设置角色失败: {e}")
            msg.reply("设置角色失败，请稍后重试。").send()

    async def _handle_persona_current(self, msg, user_jid: str, persona_manager: UserPersonaManager):
        """处理当前角色查询"""
        try:
            persona_info = persona_manager.get_user_persona_info(user_jid)

            reply_text = f"当前角色：{persona_info['persona_name']}\n" \
                        f"助手名称：{persona_info['assistant_name']}\n" \
                        f"用户称呼：{persona_info['user_name']}"
            if persona_info['user_nickname']:
                reply_text += f" ({persona_info['user_nickname']})"
            reply_text += "\n"

            if persona_info['is_default']:
                reply_text += "📌 这是系统默认角色"
            else:
                reply_text += "✨ 这是您的个人角色设定"

            msg.reply(reply_text).send()
        except Exception as e:
            logging.error(f"获取当前角色失败: {e}")
            msg.reply("获取当前角色失败，请稍后重试。").send()

    async def _handle_persona_reset(self, msg, user_jid: str, persona_manager: UserPersonaManager):
        """处理角色重置"""
        try:
            current_persona = persona_manager.get_user_persona(user_jid)
            persona_manager.reset_user_persona(user_jid)

            # 重置用户会话以确保默认角色生效
            self.chatbot.reset_session(user_jid)

            reply_text = f"✅ 角色已重置为默认角色\n" \
                        f"原角色：{current_persona}\n" \
                        f"新角色：{ACTIVE_PERSONA_NAME}\n\n" \
                        f"💡 会话已重置，新对话将使用默认角色设定"

            msg.reply(reply_text).send()
            logging.info(f"用户 {user_jid} 重置角色成功: {current_persona} -> {ACTIVE_PERSONA_NAME}")

        except Exception as e:
            logging.error(f"重置角色失败: {e}")
            msg.reply("重置角色失败，请稍后重试。").send()

if __name__ == '__main__':
    # 运行主异步函数
    # 在Python 3.7+中，可以直接使用 asyncio.run(main())
    # 为了兼容性，我们使用 get_event_loop().run_until_complete()
    # 注意：由于xmpp.process(forever=True)是阻塞的，
    # 我们不能简单地await它。slixmpp已经处理了自己的事件循环。
    # 因此，我们直接调用一个非异步的启动函数。
    # --- 新增：配置日志轮替 ---
    # 定义日志文件的路径和名称
    LOG_FILE = "bot.log"
    
    # 配置日志记录器
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

     # 清除所有现有的处理器，防止因模块导入顺序导致重复配置
    if logger.hasHandlers():
        logger.handlers.clear()
    
    # 创建一个RotatingFileHandler
    # maxBytes=5*1024*1024 表示每个文件最大5MB
    # backupCount=5 表示最多保留5个旧日志文件 (bot.log, bot.log.1, ..., bot.log.5)
    handler = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=5, encoding='utf-8'
    )
    # 创建一个日志格式器
    formatter = logging.Formatter('%(asctime)s - %(levelname)-8s - %(message)s')
    handler.setFormatter(formatter)
    
    # 将处理器添加到日志记录器
    logger.addHandler(handler)
    # （可选）如果你还想在终端看到日志，可以保留/添加一个StreamHandler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # --- 原有代码 ---
    # 移除或注释掉原来的 basicConfig，因为它会和新的配置冲突
    # logging.basicConfig(level=logging.INFO, format='%(levelname)-8s %(message)s')

    # 首先创建唯一的 UserPersonaManager 实例
    persona_manager = UserPersonaManager()
    # 然后创建 ChatBot，并将 persona_manager 注入
    chatbot = OpenAIChatBot(persona_manager)
    # 实例化XMPP机器人
    xmpp = OpenAI_XMPP_Bot(XMPP_JID, XMPP_PASSWORD, chatbot, persona_manager)
    logging.info("机器人启动，日志已配置轮替...")
    # 连接并处理
    # 如果您的服务器需要手动指定地址和端口，请使用下面的方式
    # xmpp.connect(address=(XMPP_SERVER_HOST, XMPP_SERVER_PORT))
    xmpp.connect()
    xmpp.process(forever=True)
