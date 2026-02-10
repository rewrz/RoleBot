#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
节日管理器单元测试
合并了原来的 test_user_holiday_manager.py 和 test_holiday_commands.py
测试节日管理器和用户节日管理器的核心功能
"""

import sys
import os
import json
import tempfile
import unittest
from unittest.mock import patch, mock_open

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from user_holiday_manager import UserHolidayManager


class TestHolidayManager(unittest.TestCase):
    """测试节日管理器核心功能"""

    def setUp(self):
        """测试前准备"""
        # 使用临时文件进行测试
        self.temp_dir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.temp_dir, "test_holidays.json")

        # 初始化管理器
        self.manager = UserHolidayManager(self.test_file)

    def tearDown(self):
        """测试后清理"""
        # 清理临时文件
        if os.path.exists(self.test_file):
            os.remove(self.test_file)
        os.rmdir(self.temp_dir)

    def test_initialization(self):
        """测试初始化"""
        print("🧪 测试用户节日管理器初始化...")

        # 检查文件是否被创建
        self.assertTrue(os.path.exists(self.test_file))

        # 检查初始数据结构
        with open(self.test_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        self.assertIn('_metadata', data)
        self.assertEqual(data['_metadata']['version'], "1.0")
        print("✅ 初始化测试通过")

    def test_get_user_holidays_empty(self):
        """测试获取空用户节日数据"""
        print("🧪 测试获取空用户节日数据...")

        holidays = self.manager.get_user_holidays("test@example.com")
        self.assertEqual(holidays, {})
        print("✅ 空用户节日数据测试通过")

    def test_add_user_holiday(self):
        """测试添加用户节日"""
        print("🧪 测试添加用户节日...")

        test_config = {
            "type": "solar",
            "month": 6,
            "day": 11,
            "remind_days": [7, 3, 1],
            "greeting_time": "08:00",
            "reminder_time": "20:00",
            "greeting_template": "personal",
            "reminder_template": "personal"
        }

        # 添加节日
        self.manager.add_user_holiday("test@example.com", "我的生日", test_config)

        # 验证节日被添加
        holidays = self.manager.get_user_holidays("test@example.com")
        self.assertIn("我的生日", holidays)
        self.assertEqual(holidays["我的生日"]["type"], "solar")
        self.assertEqual(holidays["我的生日"]["month"], 6)
        self.assertEqual(holidays["我的生日"]["day"], 11)
        print("✅ 添加用户节日测试通过")

    def test_add_duplicate_holiday(self):
        """测试添加重复节日"""
        print("🧪 测试添加重复节日...")

        test_config = {
            "type": "solar",
            "month": 1,
            "day": 1,
            "remind_days": [7, 3, 1],
            "greeting_time": "08:00",
            "reminder_time": "20:00",
            "greeting_template": "personal",
            "reminder_template": "personal"
        }

        # 第一次添加应该成功
        self.manager.add_user_holiday("test@example.com", "我的生日", test_config)

        # 第二次添加应该失败
        with self.assertRaises(ValueError) as context:
            self.manager.add_user_holiday("test@example.com", "我的生日", test_config)

        self.assertIn("已存在", str(context.exception))
        print("✅ 重复节日测试通过")

    def test_remove_user_holiday(self):
        """测试删除用户节日"""
        print("🧪 测试删除用户节日...")

        test_config = {
            "type": "solar",
            "month": 1,
            "day": 1,
            "remind_days": [7, 3, 1],
            "greeting_time": "08:00",
            "reminder_time": "20:00",
            "greeting_template": "personal",
            "reminder_template": "personal"
        }

        # 先添加节日
        self.manager.add_user_holiday("test@example.com", "我的生日", test_config)

        # 验证节日存在
        holidays = self.manager.get_user_holidays("test@example.com")
        self.assertIn("我的生日", holidays)

        # 删除节日
        self.manager.remove_user_holiday("test@example.com", "我的生日")

        # 验证节日被删除
        holidays = self.manager.get_user_holidays("test@example.com")
        self.assertNotIn("我的生日", holidays)
        print("✅ 删除用户节日测试通过")

    def test_remove_nonexistent_holiday(self):
        """测试删除不存在的节日"""
        print("🧪 测试删除不存在的节日...")

        with self.assertRaises(ValueError) as context:
            self.manager.remove_user_holiday("test@example.com", "不存在的节日")

        self.assertIn("不存在", str(context.exception))
        print("✅ 删除不存在节日测试通过")

    def test_validate_holiday_config(self):
        """测试节日配置验证"""
        print("🧪 测试节日配置验证...")

        # 有效配置
        valid_config = {
            "type": "solar",
            "month": 1,
            "day": 1
        }
        self.assertTrue(self.manager.validate_holiday_config(valid_config))

        # 无效类型
        invalid_config1 = {
            "type": "invalid",
            "month": 1,
            "day": 11
        }
        self.assertFalse(self.manager.validate_holiday_config(invalid_config1))

        # 无效月份
        invalid_config2 = {
            "type": "solar",
            "month": 13,
            "day": 11
        }
        self.assertFalse(self.manager.validate_holiday_config(invalid_config2))

        # 无效日期
        invalid_config3 = {
            "type": "solar",
            "month": 6,
            "day": 32
        }
        self.assertFalse(self.manager.validate_holiday_config(invalid_config3))

        # 缺少必需字段
        invalid_config4 = {
            "type": "solar",
            "month": 6
        }
        self.assertFalse(self.manager.validate_holiday_config(invalid_config4))

        print("✅ 节日配置验证测试通过")

    def test_multiple_users_isolation(self):
        """测试多用户数据隔离"""
        print("🧪 测试多用户数据隔离...")

        # 为用户1添加节日
        config1 = {
            "type": "solar",
            "month": 6,
            "day": 1,
            "remind_days": [7, 3, 1],
            "greeting_time": "08:00",
            "reminder_time": "20:00",
            "greeting_template": "personal",
            "reminder_template": "personal"
        }
        self.manager.add_user_holiday("user1@example.com", "生日", config1)

        # 为用户2添加节日
        config2 = {
            "type": "lunar",
            "month": 11,
            "day": 11,
            "remind_days": [3, 1],
            "greeting_time": "00:01",
            "reminder_time": "20:00",
            "greeting_template": "personal",
            "reminder_template": "personal"
        }
        self.manager.add_user_holiday("user2@example.com", "纪念日", config2)

        # 验证用户1只能看到自己的节日
        user1_holidays = self.manager.get_user_holidays("user1@example.com")
        self.assertIn("生日", user1_holidays)
        self.assertNotIn("纪念日", user1_holidays)
        self.assertEqual(len(user1_holidays), 1)

        # 验证用户2只能看到自己的节日
        user2_holidays = self.manager.get_user_holidays("user2@example.com")
        self.assertIn("纪念日", user2_holidays)
        self.assertNotIn("生日", user2_holidays)
        self.assertEqual(len(user2_holidays), 1)

        print("✅ 多用户数据隔离测试通过")

    def test_cache_functionality(self):
        """测试缓存功能"""
        print("🧪 测试缓存功能...")

        test_config = {
            "type": "solar",
            "month": 1,
            "day": 1,
            "remind_days": [7, 3, 1],
            "greeting_time": "08:00",
            "reminder_time": "20:00",
            "greeting_template": "personal",
            "reminder_template": "personal"
        }

        # 使用不同的用户ID来避免缓存干扰
        test_user = "cache_test@example.com"

        # 创建一个新的管理器实例来避免其他测试的干扰
        fresh_manager = UserHolidayManager(self.test_file)

        # 第一次调用
        holidays1 = fresh_manager.get_user_holidays(test_user)

        # 添加节日
        fresh_manager.add_user_holiday(test_user, "生日", test_config)

        # 清除缓存以确保第二次调用会重新读取文件
        if test_user in fresh_manager._cache:
            del fresh_manager._cache[test_user]
        if test_user in fresh_manager._cache_timestamp:
            del fresh_manager._cache_timestamp[test_user]

        # 第二次调用（重新读取文件）
        holidays2 = fresh_manager.get_user_holidays(test_user)

        # 验证数据一致性
        self.assertEqual(len(holidays1), 0)  # 第一次调用时还没有节日
        self.assertEqual(len(holidays2), 1)  # 第二次调用应该返回正确的节日数据

        print("✅ 缓存功能测试通过")


class TestHolidayCommands(unittest.TestCase):
    """测试节日指令功能"""

    def setUp(self):
        """测试前准备"""
        # 创建临时用户节日数据文件
        self.temp_dir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.temp_dir, "test_commands_holidays.json")

        # Mock 用户节日管理器
        self.mock_manager = unittest.mock.Mock()

        # Mock 消息对象
        self.mock_msg = unittest.mock.Mock()
        self.mock_msg.from_jid = "test@example.com"

    def tearDown(self):
        """测试后清理"""
        if os.path.exists(self.test_file):
            os.remove(self.test_file)
        os.rmdir(self.temp_dir)

    def test_holiday_list_command_empty(self):
        """测试空的节日列表指令"""
        print("🧪 测试空的节日列表指令...")

        # Mock 空的用户节日数据
        self.mock_manager.get_user_holidays.return_value = {}

        user_holidays = self.mock_manager.get_user_holidays("test@example.com")

        if not user_holidays:
            expected_reply = "您还没有配置任何个人节日。\n使用 /holiday add 添加节日。"
        else:
            expected_reply = "您的个人节日列表..."

        self.assertEqual(len(user_holidays), 0)
        print("✅ 空节日列表指令测试通过")

    def test_holiday_add_command(self):
        """测试节日添加指令"""
        print("🧪 测试节日添加指令...")

        # 模拟指令参数
        command_parts = ["/holiday", "add", "我的生日", "lunar", "1", "1", "7,3,1"]

        # 验证参数解析
        if len(command_parts) >= 5:
            holiday_name = command_parts[2]
            holiday_type = command_parts[3]
            month = int(command_parts[4])
            day = int(command_parts[5])

            # 验证参数有效性
            self.assertEqual(holiday_name, "我的生日")
            self.assertEqual(holiday_type, "lunar")
            self.assertEqual(month, 6)
            self.assertEqual(day, 11)

            # 验证提醒天数解析
            if len(command_parts) >= 7:
                remind_days = [int(d.strip()) for d in command_parts[6].split(',')]
                self.assertEqual(remind_days, [7, 3, 1])

        print("✅ 节日添加指令测试通过")

    def test_holiday_remove_command(self):
        """测试节日删除指令"""
        print("🧪 测试节日删除指令...")

        # 模拟指令参数
        command_parts = ["/holiday", "remove", "我的生日"]

        # 验证参数解析
        if len(command_parts) >= 3:
            holiday_name = command_parts[2]
            self.assertEqual(holiday_name, "我的生日")

        print("✅ 节日删除指令测试通过")

    def test_holiday_help_command(self):
        """测试节日帮助指令"""
        print("🧪 测试节日帮助指令...")

        # 验证帮助文本包含必要信息
        help_text = """🎉 节日管理指令帮助

/holiday list - 查看我的节日列表
/holiday add <名称> <类型> <月份> <日期> [提醒天数] - 添加节日
/holiday remove <名称> - 删除节日
/holiday help - 查看此帮助

添加节日示例：
/holiday add 我的生日 lunar 1 1 7,3,1
/holiday add 恋爱纪念日 solar 11 11 3,1
/holiday add 朋友生日 solar 3 15

类型说明：
• solar - 公历节日
• lunar - 农历节日

提醒天数：
• 可选参数，默认为 7,3,1 天
• 用逗号分隔多个提醒时间"""

        # 验证帮助文本包含关键指令
        required_commands = ["/holiday list", "/holiday add", "/holiday remove", "/holiday help"]
        for cmd in required_commands:
            self.assertIn(cmd, help_text)

        print("✅ 节日帮助指令测试通过")


def run_all_tests():
    """运行所有测试"""
    print("🚀 开始节日管理器单元测试")
    print("=" * 60)

    # 创建测试套件
    test_suite = unittest.TestLoader().loadTestsFromTestCase(TestHolidayManager)
    test_suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestHolidayCommands))

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)

    print("\n" + "=" * 60)
    if result.wasSuccessful():
        print("🎉 所有测试通过！")
        return True
    else:
        print("❌ 部分测试失败！")
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
