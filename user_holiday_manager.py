# -*- coding: utf-8 -*-
import json
import os
import logging
import time
from typing import Dict, List, Any

class UserHolidayManager:
    """用户节日数据管理器 - 处理用户个人节日的增删改查"""

    def __init__(self, data_file: str = "user_data/user_holidays.json"):
        """
        初始化用户节日管理器

        Args:
            data_file: 用户节日数据文件路径
        """
        self.data_file = data_file
        self._ensure_data_file()
        self._cache = {}
        self._cache_timestamp = {}
        self.cache_timeout = 300  # 缓存5分钟

    def _ensure_data_file(self):
        """确保数据文件和目录存在"""
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(self.data_file), exist_ok=True)

            # 如果文件不存在，创建初始文件
            if not os.path.exists(self.data_file):
                initial_data = {
                    "_metadata": {
                        "version": "1.0",
                        "description": "用户个人节日数据存储",
                        "created_at": "2025-01-01T00:00:00"
                    }
                }
                with open(self.data_file, 'w', encoding='utf-8') as f:
                    json.dump(initial_data, f, ensure_ascii=False, indent=2)
                logging.info(f"创建用户节日数据文件: {self.data_file}")
        except Exception as e:
            logging.error(f"初始化用户节日数据文件失败: {e}")
            raise

    def _is_cache_valid(self, user_jid: str) -> bool:
        """检查用户缓存是否有效"""
        if user_jid not in self._cache_timestamp:
            return False
        return (time.time() - self._cache_timestamp[user_jid]) < self.cache_timeout

    def get_user_holidays(self, user_jid: str) -> Dict[str, Any]:
        """
        获取指定用户的节日配置

        Args:
            user_jid: 用户JID

        Returns:
            该用户的节日配置字典
        """
        try:
            # 检查缓存
            if self._is_cache_valid(user_jid):
                return self._cache[user_jid]

            # 读取数据文件
            with open(self.data_file, 'r', encoding='utf-8') as f:
                all_data = json.load(f)

            # 获取用户节日数据
            user_holidays = all_data.get(user_jid, {})

            # 更新缓存
            self._cache[user_jid] = user_holidays
            self._cache_timestamp[user_jid] = time.time()

            return user_holidays
        except Exception as e:
            logging.error(f"获取用户 {user_jid} 节日数据失败: {e}")
            return {}

    def set_user_holidays(self, user_jid: str, holidays: Dict[str, Any]):
        """
        设置指定用户的节日配置

        Args:
            user_jid: 用户JID
            holidays: 节日配置字典
        """
        try:
            # 读取现有数据
            with open(self.data_file, 'r', encoding='utf-8') as f:
                all_data = json.load(f)

            # 更新用户数据
            all_data[user_jid] = holidays

            # 写回文件
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)

            # 更新缓存
            self._cache[user_jid] = holidays
            self._cache_timestamp[user_jid] = time.time()

            logging.info(f"已更新用户 {user_jid} 的节日配置，包含 {len(holidays)} 个节日")
        except Exception as e:
            logging.error(f"设置用户 {user_jid} 节日数据失败: {e}")
            raise

    def add_user_holiday(self, user_jid: str, holiday_name: str, holiday_config: Dict[str, Any]):
        """
        为用户添加单个节日

        Args:
            user_jid: 用户JID
            holiday_name: 节日名称
            holiday_config: 节日配置
        """
        try:
            # 清除该用户的缓存，确保下次获取时会重新读取文件
            if user_jid in self._cache:
                del self._cache[user_jid]
            if user_jid in self._cache_timestamp:
                del self._cache_timestamp[user_jid]

            current_holidays = self.get_user_holidays(user_jid)

            # 检查节日是否已存在
            if holiday_name in current_holidays:
                raise ValueError(f"节日 '{holiday_name}' 已存在")

            # 添加节日
            current_holidays[holiday_name] = holiday_config
            self.set_user_holidays(user_jid, current_holidays)

            logging.info(f"用户 {user_jid} 添加节日成功: {holiday_name}")
        except Exception as e:
            logging.error(f"为用户 {user_jid} 添加节日失败: {e}")
            raise

    def remove_user_holiday(self, user_jid: str, holiday_name: str):
        """
        删除用户的一个节日

        Args:
            user_jid: 用户JID
            holiday_name: 节日名称
        """
        try:
            current_holidays = self.get_user_holidays(user_jid)

            if holiday_name not in current_holidays:
                raise ValueError(f"节日 '{holiday_name}' 不存在")

            # 删除节日
            del current_holidays[holiday_name]
            self.set_user_holidays(user_jid, current_holidays)

            logging.info(f"用户 {user_jid} 删除节日成功: {holiday_name}")
        except Exception as e:
            logging.error(f"为用户 {user_jid} 删除节日失败: {e}")
            raise

    def list_user_holidays(self, user_jid: str) -> List[str]:
        """
        获取用户的所有节日名称列表

        Args:
            user_jid: 用户JID

        Returns:
            节日名称列表
        """
        user_holidays = self.get_user_holidays(user_jid)
        return list(user_holidays.keys())

    def validate_holiday_config(self, config: Dict[str, Any]) -> bool:
        """
        验证节日配置的有效性

        Args:
            config: 节日配置

        Returns:
            是否有效
        """
        required_fields = ["type", "month", "day"]
        for field in required_fields:
            if field not in config:
                return False

        # 验证类型
        if config["type"] not in ["solar", "lunar"]:
            return False

        # 验证月份和日期范围
        if not (1 <= config["month"] <= 12):
            return False
        if not (1 <= config["day"] <= 31):
            return False

        return True
