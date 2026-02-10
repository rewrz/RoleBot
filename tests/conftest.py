#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
共享测试配置和fixtures
用于所有测试模块的通用配置和辅助函数
"""

import os
import sys
import json
import tempfile
import pytest
from unittest.mock import Mock, MagicMock

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)


@pytest.fixture
def temp_dir():
    """临时目录fixture"""
    temp_path = tempfile.mkdtemp()
    yield temp_path
    # 清理临时目录
    import shutil
    shutil.rmtree(temp_path, ignore_errors=True)


@pytest.fixture
def temp_file(temp_dir):
    """临时文件fixture"""
    temp_file_path = os.path.join(temp_dir, "test_data.json")
    yield temp_file_path


@pytest.fixture
def sample_user_data():
    """示例用户数据fixture"""
    return {
        "test@example.com": {
            "我的生日": {
                "type": "solar",
                "month": 1,
                "day": 1,
                "remind_days": [7, 3, 1],
                "greeting_time": "08:00",
                "reminder_time": "20:00",
                "greeting_template": "personal",
                "reminder_template": "personal"
            }
        },
        "_metadata": {
            "version": "1.0",
            "description": "测试用户数据"
        }
    }


@pytest.fixture
def mock_message():
    """模拟XMPP消息fixture"""
    mock_msg = Mock()
    mock_msg.from_jid = "test@example.com"
    mock_msg.body = "/test command"
    mock_msg.reply = Mock()
    mock_msg.send = Mock()
    return mock_msg


@pytest.fixture
def mock_chatbot():
    """模拟聊天机器人fixture"""
    mock_bot = Mock()
    mock_bot.sessions = {}
    mock_bot.get_response = Mock(return_value="测试回复")
    mock_bot.reset_session = Mock()
    mock_bot.cleanup_expired_sessions = Mock()
    return mock_bot


@pytest.fixture
def sample_holiday_config():
    """示例节日配置fixture"""
    return {
        "type": "solar",
        "month": 6,
        "day": 11,
        "remind_days": [7, 3, 1],
        "greeting_time": "08:00",
        "reminder_time": "20:00",
        "greeting_template": "personal",
        "reminder_template": "personal"
    }


@pytest.fixture
def sample_persona_metadata():
    """示例角色卡元数据fixture"""
    return {
        "assistant_name": "牧濑红莉栖",
        "user_name": "冈部",
        "user_nickname": "凤凰院凶真"
    }


@pytest.fixture
def sample_persona_data():
    """示例角色数据fixture"""
    return {
        "user1@example.com": "Makise Kurisu",
        "user2@example.com": "Kato Megumi",
        "_metadata": {
            "version": "1.0",
            "description": "测试用户角色数据"
        }
    }


@pytest.fixture
def mock_persona_manager():
    """模拟用户角色管理器fixture"""
    mock_manager = Mock()
    mock_manager.get_user_persona = Mock(return_value="Itsuka Kotori")
    mock_manager.set_user_persona = Mock(return_value=True)
    mock_manager.reset_user_persona = Mock()
    mock_manager.get_user_persona_info = Mock(return_value={
        "persona_name": "Itsuka Kotori",
        "assistant_name": "五河琴里",
        "user_name": "士道",
        "user_nickname": "",
        "is_default": True
    })
    mock_manager.get_all_personas = Mock(return_value=[
        {
            "name": "Itsuka Kotori",
            "assistant_name": "五河琴里",
            "user_name": "士道",
            "user_nickname": "",
            "is_default": True
        },
        {
            "name": "Makise Kurisu",
            "assistant_name": "牧濑红莉栖",
            "user_name": "冈部",
            "user_nickname": "凤凰院凶真",
            "is_default": False
        }
    ])
    return mock_manager


@pytest.fixture
def test_user_personas():
    """测试用户角色数据fixture"""
    return {
        "alice@example.com": "Makise Kurisu",
        "bob@example.com": "Kato Megumi",
        "charlie@example.com": "Itsuka Kotori"
    }


def create_test_holiday_file(file_path, data):
    """创建测试节日文件辅助函数"""
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_test_holiday_file(file_path):
    """加载测试节日文件辅助函数"""
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


class TestDataGenerator:
    """测试数据生成器类"""

    @staticmethod
    def generate_user_holidays(user_count=3, holidays_per_user=2):
        """生成多个用户的节日数据"""
        users_data = {}

        for i in range(user_count):
            user_jid = f"user{i}@example.com"
            user_holidays = {}

            for j in range(holidays_per_user):
                user_holidays[f"节日{j}"] = {
                    "type": "solar",
                    "month": (i + j + 1) % 12 + 1,
                    "day": (i + j + 1) % 28 + 1,
                    "remind_days": [7, 3, 1],
                    "greeting_time": "08:00",
                    "reminder_time": "20:00",
                    "greeting_template": "personal",
                    "reminder_template": "personal"
                }

            users_data[user_jid] = user_holidays

        users_data["_metadata"] = {
            "version": "1.0",
            "description": "测试生成的用户节日数据"
        }

        return users_data

    @staticmethod
    def generate_holiday_events(count=5):
        """生成节日事件数据"""
        events = []

        for i in range(count):
            events.append({
                "name": f"节日{i}",
                "event_type": "greeting" if i % 2 == 0 else "reminder",
                "send_time": f"0{i}:00",
                "template": "personal",
                "priority": i
            })

        return events
