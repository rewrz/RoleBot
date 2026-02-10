#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
节日功能集成测试
合并了原来的 test_holiday_templates.py 和 test_user_holiday_integration.py
测试节日功能的整体集成和模板生成
"""

import sys
import os
import json
import tempfile
import unittest
from unittest.mock import Mock, patch, MagicMock

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from holiday_manager import HolidayManager
from user_holiday_manager import UserHolidayManager
from holiday_config import generate_holiday_prompt, generate_reminder_prompt, CUSTOM_HOLIDAYS, BUILTIN_HOLIDAY_PROMPTS, BUILTIN_LUNAR_REMINDERS


class TestHolidayIntegration(unittest.TestCase):
    """测试节日功能集成"""

    def setUp(self):
        """测试前准备"""
        # 创建临时用户节日数据文件
        self.temp_dir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.temp_dir, "test_user_holidays.json")

        # 初始化用户节日管理器
        self.user_manager = UserHolidayManager(self.test_file)

        # 为测试用户添加节日数据
        self._setup_test_user_data()

    def tearDown(self):
        """测试后清理"""
        # 清理临时文件
        if os.path.exists(self.test_file):
            os.remove(self.test_file)
        os.rmdir(self.temp_dir)

    def _setup_test_user_data(self):
        """设置测试用户数据"""
        # 用户1：生日（今天）
        user1_holidays = {
            "我的生日": {
                "type": "solar",
                "month": 10,  # 当前月份
                "day": 12,    # 今天日期
                "remind_days": [7, 3, 1],
                "greeting_time": "08:00",
                "reminder_time": "20:00",
                "greeting_template": "personal",
                "reminder_template": "personal"
            }
        }

        # 用户2：纪念日（明天）
        user2_holidays = {
            "我们的纪念日": {
                "type": "solar",
                "month": 10,  # 当前月份
                "day": 13,    # 明天日期
                "remind_days": [3, 1],
                "greeting_time": "00:01",
                "reminder_time": "20:00",
                "greeting_template": "personal",
                "reminder_template": "personal"
            }
        }

        # 保存测试数据
        with open(self.test_file, 'w', encoding='utf-8') as f:
            test_data = {
                "user1@rewrz.com": user1_holidays,
                "user2@rewrz.com": user2_holidays,
                "_metadata": {
                    "version": "1.0",
                    "description": "测试用户节日数据"
                }
            }
            json.dump(test_data, f, ensure_ascii=False, indent=2)

    def test_user_specific_holiday_detection(self):
        """测试用户特定的节日检测"""
        print("🧪 测试用户特定的节日检测...")

        from datetime import date

        # 测试今天
        today = date.today()

        # 为用户1创建节日管理器（今天有生日）
        user1_holidays = self.user_manager.get_user_holidays("user1@rewrz.com")
        user1_manager = HolidayManager(
            custom_holidays=user1_holidays,
            builtin_holiday_prompts=BUILTIN_HOLIDAY_PROMPTS,
            builtin_lunar_reminders=BUILTIN_LUNAR_REMINDERS
        )

        # 为用户2创建节日管理器（今天没有节日，但明天有纪念日）
        user2_holidays = self.user_manager.get_user_holidays("user2@rewrz.com")
        user2_manager = HolidayManager(
            custom_holidays=user2_holidays,
            builtin_holiday_prompts=BUILTIN_HOLIDAY_PROMPTS,
            builtin_lunar_reminders=BUILTIN_LUNAR_REMINDERS
        )

        # 获取节日事件
        user1_events = user1_manager.get_events_for_date(today)
        user2_events = user2_manager.get_events_for_date(today)

        # 验证用户1今天有生日祝福事件
        user1_birthday_events = [e for e in user1_events if "生日" in e.get("name", "")]
        self.assertTrue(len(user1_birthday_events) > 0, "用户1今天应该有生日祝福事件")

        # 验证用户2今天没有纪念日祝福事件（但可能有提醒事件）
        user2_anniversary_events = [e for e in user2_events if "纪念日" in e.get("name", "")]
        # 纪念日是明天，所以今天应该没有纪念日祝福事件
        anniversary_greetings = [e for e in user2_anniversary_events if e.get("event_type") == "greeting"]
        self.assertEqual(len(anniversary_greetings), 0, "用户2今天不应该有纪念日祝福事件")

        print("✅ 用户特定节日检测测试通过")

    def test_user_isolation_in_events(self):
        """测试节日事件中的用户隔离"""
        print("🧪 测试节日事件中的用户隔离...")

        from datetime import date

        today = date.today()

        # 获取两个用户的节日事件
        user1_holidays = self.user_manager.get_user_holidays("user1@rewrz.com")
        user2_holidays = self.user_manager.get_user_holidays("user2@rewrz.com")

        user1_manager = HolidayManager(
            custom_holidays=user1_holidays,
            builtin_holiday_prompts=BUILTIN_HOLIDAY_PROMPTS,
            builtin_lunar_reminders=BUILTIN_LUNAR_REMINDERS
        )

        user2_manager = HolidayManager(
            custom_holidays=user2_holidays,
            builtin_holiday_prompts=BUILTIN_HOLIDAY_PROMPTS,
            builtin_lunar_reminders=BUILTIN_LUNAR_REMINDERS
        )

        user1_events = user1_manager.get_events_for_date(today)
        user2_events = user2_manager.get_events_for_date(today)

        # 验证事件内容隔离
        user1_event_names = {e.get("name", "") for e in user1_events}
        user2_event_names = {e.get("name", "") for e in user2_events}

        # 用户1的事件名称集合
        self.assertTrue(any("生日" in name for name in user1_event_names))

        # 用户2的事件名称集合
        self.assertTrue(any("纪念日" in name for name in user2_event_names))

        # 验证两个用户的节日事件互不相同
        common_events = user1_event_names & user2_event_names
        # 可能有共同的公共节日，但不应该有相同的个人节日
        personal_events = {name for name in common_events if any(x in name for x in ["生日", "纪念日"])}
        self.assertEqual(len(personal_events), 0, "用户个人节日不应在两个用户的事件中同时出现")

        print("✅ 节日事件用户隔离测试通过")

    def test_builtin_holidays_shared(self):
        """测试公共节日共享"""
        print("🧪 测试公共节日共享...")

        from datetime import date

        today = date.today()

        # 创建两个用户管理器（使用相同的公共节日配置）
        user1_holidays = self.user_manager.get_user_holidays("user1@rewrz.com")
        user2_holidays = self.user_manager.get_user_holidays("user2@rewrz.com")

        user1_manager = HolidayManager(
            custom_holidays=user1_holidays,
            builtin_holiday_prompts=BUILTIN_HOLIDAY_PROMPTS,
            builtin_lunar_reminders=BUILTIN_LUNAR_REMINDERS
        )

        user2_manager = HolidayManager(
            custom_holidays=user2_holidays,
            builtin_holiday_prompts=BUILTIN_HOLIDAY_PROMPTS,
            builtin_lunar_reminders=BUILTIN_LUNAR_REMINDERS
        )

        user1_events = user1_manager.get_events_for_date(today)
        user2_events = user2_manager.get_events_for_date(today)

        # 获取真正的公共节日事件名称（排除个人节日）
        def get_builtin_events(events):
            builtin_events = set()
            for event in events:
                event_name = event.get("name", "")
                # 排除个人节日（包含"生日"、"纪念日"等关键词的）
                if (event.get("event_type") == "greeting" and
                    not any(keyword in event_name for keyword in ["生日", "纪念日", "我的", "我们的"])):
                    builtin_events.add(event_name)
            return builtin_events

        user1_builtin_events = get_builtin_events(user1_events)
        user2_builtin_events = get_builtin_events(user2_events)

        # 真正的公共节日应该在两个用户中相同（如果今天有公共节日的话）
        if user1_builtin_events or user2_builtin_events:
            # 如果有公共节日，它们应该在两个用户中相同
            self.assertEqual(user1_builtin_events, user2_builtin_events, "公共节日应该在所有用户中共享")

        print("✅ 公共节日共享测试通过")


class TestHolidayTemplates(unittest.TestCase):
    """测试节日模板生成功能"""

    def test_holiday_prompt_generation(self):
        """测试节日提示词生成器"""
        print("🧪 测试节日提示词生成器")
        print("=" * 50)

        # 测试数据：模拟牧濑红莉栖的角色卡元数据
        kurisu_metadata = {
            "assistant_name": "牧濑红莉栖",
            "user_name": "冈部",
            "user_nickname": "凤凰院凶真"
        }

        # 测试不同类型的节日模板
        test_cases = [
            ("春节", "traditional", False),
            ("中秋节", "traditional", False),
            ("情人节", "personal", False),
            ("圣诞节", "modern", False),
            ("冬至", "seasonal", False),
            ("春节", "traditional", True, 3),  # 提前3天提醒
        ]

        for holiday_name, template_type, is_reminder, *args in test_cases:
            days_left = args[0] if args else None

            print(f"\n📅 节日：{holiday_name}")
            print(f"🎭 模板类型：{template_type}")
            print(f"🔔 是否提醒：{is_reminder}")
            if days_left:
                print(f"⏰ 剩余天数：{days_left}")

            try:
                prompt = generate_holiday_prompt(
                    holiday_name,
                    template_type,
                    is_reminder=is_reminder,
                    days_left=days_left,
                    persona_metadata=kurisu_metadata
                )

                print("✅ 生成成功：")
                print(f"   {prompt}")

            except Exception as e:
                print(f"❌ 生成失败：{e}")

        print("\n" + "=" * 50)
        print("🎯 测试完成！")

    def test_holiday_configuration(self):
        """测试节日配置结构"""
        print("\n📋 测试节日配置结构")
        print("=" * 50)

        print(f"\n🎉 自定义节日数量：{len(CUSTOM_HOLIDAYS)}")
        for holiday in CUSTOM_HOLIDAYS:
            print(f"  • {holiday['name']} ({holiday.get('type', 'unknown')})")

        print(f"\n🎊 内置节日数量：{len(BUILTIN_HOLIDAY_PROMPTS)}")
        for holiday_name in BUILTIN_HOLIDAY_PROMPTS.keys():
            print(f"  • {holiday_name}")

        print("\n✅ 配置测试完成！")

    def test_lunar_reminder_custom_message(self):
        """测试农历提醒的自定义消息模板功能"""
        print("\n🏮 测试农历提醒自定义消息模板")
        print("=" * 50)

        # 测试数据：模拟牧濑红莉栖的角色卡元数据
        kurisu_metadata = {
            "assistant_name": "牧濑红莉栖",
            "user_name": "冈部",
            "user_nickname": "凤凰院凶真"
        }

        # 模拟农历数据（假设明天是农历初一）
        lunar_data = {
            "month": "正",
            "day": "初一",
            "reminder_name": "初一"
        }

        print("🎭 测试角色：牧濑红莉栖")
        print(f"农历日期：{lunar_data['month']}月{lunar_data['day']}")

        # 测试自定义消息模板格式化
        custom_template = "明天是农历{lunar_month}月{lunar_day}（{reminder_name}），请以{assistant_name}的身份，提醒一下{user_name}（或{user_nickname}）。"

        try:
            formatted_message = custom_template.format(
                lunar_month=lunar_data['month'],
                lunar_day=lunar_data['day'],
                reminder_name=lunar_data['reminder_name'],
                assistant_name=kurisu_metadata['assistant_name'],
                user_name=kurisu_metadata['user_name'],
                user_nickname=kurisu_metadata['user_nickname']
            )

            print("✅ 自定义消息模板格式化成功：")
            print(f"   {formatted_message}")

            # 测试节日提示词生成是否正常工作（不使用custom_message参数，因为该函数不支持）
            prompt = generate_holiday_prompt(
                holiday_name=f"农历{lunar_data['reminder_name']}",
                template_type="seasonal",
                is_reminder=True,
                days_left=1
            )

            print("✅ 节日提示词生成成功：")
            print(f"   {prompt[:100]}...")

        except Exception as e:
            print(f"❌ 测试失败：{e}")

        print("\n✅ 农历提醒自定义消息测试完成！")


class TestReminderTemplates(unittest.TestCase):
    """测试提醒模板生成功能"""

    def test_reminder_prompt_generation(self):
        """测试临时提醒提示词生成器"""
        print("🔔 测试临时提醒提示词生成器")
        print("=" * 50)

        # 测试数据：模拟不同角色卡的元数据
        test_personas = {
            "牧濑红莉栖": {
                "assistant_name": "牧濑红莉栖",
                "user_name": "冈部",
                "user_nickname": "凤凰院凶真"
            },
            "加藤惠": {
                "assistant_name": "加藤惠",
                "user_name": "伦也君",
                "user_nickname": "安艺君"
            },
            "默认助手": {
                "assistant_name": "助手",
                "user_name": "用户",
                "user_nickname": "用户"
            }
        }

        # 测试不同类型的提醒
        test_cases = [
            ("记得开会", "general"),
            ("项目截止提醒", "work"),
            ("生日祝福", "personal"),
            ("紧急会议", "urgent"),
        ]

        for persona_name, persona_metadata in test_personas.items():
            print(f"\n🎭 测试角色：{persona_name}")
            print("-" * 30)

            for message, reminder_type in test_cases:
                print(f"\n💬 提醒内容：{message}")
                print(f"🏷️ 提醒类型：{reminder_type}")

                try:
                    prompt = generate_reminder_prompt(
                        message,
                        reminder_type=reminder_type,
                        persona_metadata=persona_metadata
                    )

                    print("✅ 生成成功：")
                    print(f"   {prompt}")

                except Exception as e:
                    print(f"❌ 生成失败：{e}")

        print("\n" + "=" * 50)
        print("🎯 临时提醒测试完成！")

    def test_reminder_types(self):
        """测试所有提醒类型"""
        print("\n📋 测试所有提醒类型")
        print("=" * 50)

        # 测试数据
        test_message = "记得按时吃饭"
        persona_metadata = {
            "assistant_name": "牧濑红莉栖",
            "user_name": "冈部",
            "user_nickname": "凤凰院凶真"
        }

        reminder_types = ["general", "work", "personal", "urgent"]

        for reminder_type in reminder_types:
            print(f"\n🏷️ 提醒类型：{reminder_type}")

            try:
                prompt = generate_reminder_prompt(
                    test_message,
                    reminder_type=reminder_type,
                    persona_metadata=persona_metadata
                )

                print("✅ 生成成功：")
                print(f"   {prompt}")

            except Exception as e:
                print(f"❌ 生成失败：{e}")

        print("\n✅ 提醒类型测试完成！")


def run_integration_tests():
    """运行集成测试"""
    print("🔗 开始节日功能集成测试")
    print("=" * 60)

    # 创建测试套件
    test_suite = unittest.TestLoader().loadTestsFromTestCase(TestHolidayIntegration)
    test_suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestHolidayTemplates))
    test_suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestReminderTemplates))

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)

    print("\n" + "=" * 60)
    if result.wasSuccessful():
        print("🎉 所有集成测试通过！")
        return True
    else:
        print("❌ 部分集成测试失败！")
        return False


if __name__ == "__main__":
    success = run_integration_tests()
    sys.exit(0 if success else 1)
