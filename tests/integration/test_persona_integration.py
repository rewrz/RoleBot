#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
用户角色管理集成测试
测试角色管理与聊天机器人、XMPP机器人的集成功能
"""

import sys
import os
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from user_persona_manager import UserPersonaManager
from openai_chatbot import OpenAIChatBot
from config import PERSONAS, ACTIVE_PERSONA_NAME


class TestPersonaIntegration(unittest.TestCase):
    """测试角色管理集成功能"""

    def setUp(self):
        """测试前准备"""
        # 创建临时文件用于测试
        self.temp_dir = tempfile.mkdtemp()
        self.persona_file = os.path.join(self.temp_dir, "test_personas.json")

        # 初始化用户角色管理器
        self.persona_manager = UserPersonaManager(self.persona_file)

        # Mock OpenAI客户端避免实际API调用
        with patch('openai.AsyncOpenAI'):
            self.chatbot = OpenAIChatBot()

        # 【核心修复】将 chatbot 内部的 manager 替换为测试专用的 manager
        self.chatbot.persona_manager = self.persona_manager

    def tearDown(self):
        """测试后清理"""
        # 清理临时文件
        if os.path.exists(self.persona_file):
            os.remove(self.persona_file)
        os.rmdir(self.temp_dir)

    def test_chatbot_persona_initialization(self):
        """测试聊天机器人角色初始化"""
        print("🧪 测试聊天机器人角色初始化...")

        # 测试默认角色初始化
        self.assertEqual(self.chatbot.default_persona["metadata"]["assistant_name"], "AI助手")
        self.assertEqual(self.chatbot.default_persona["metadata"]["user_name"], "用户")
        print("✅ 聊天机器人角色初始化测试通过")

    def test_user_persona_selection(self):
        """测试用户角色选择"""
        print("🧪 测试用户角色选择...")

        # 设置用户角色
        test_user = "integration_test@example.com"
        self.persona_manager.set_user_persona(test_user, "Makise Kurisu")

        # 获取用户角色
        selected_persona = self.persona_manager.get_user_persona(test_user)
        self.assertEqual(selected_persona, "Makise Kurisu")

        # 验证角色配置存在
        self.assertIn(selected_persona, PERSONAS)
        persona_config = PERSONAS[selected_persona]
        self.assertIn("prompt", persona_config)
        self.assertIn("metadata", persona_config)
        print("✅ 用户角色选择测试通过")

    async def test_session_initialization_with_persona(self):
        """测试会话初始化时的角色应用"""
        print("🧪 测试会话初始化时的角色应用...")

        test_user = "session_test@example.com"

        # 设置用户角色
        self.persona_manager.set_user_persona(test_user, "Kato Megumi")

        # 模拟会话初始化（会调用get_response，而get_response会初始化会话）
        with patch.object(self.chatbot.api_manager, 'client'):
            # Mock API调用
            mock_response = Mock()
            mock_response.choices = [Mock()]
            mock_response.choices[0].message.content = "测试回复"
            self.chatbot.api_manager.client.chat.completions.create = Mock(return_value=mock_response)

            # 调用get_response会触发会话初始化
            response = await self.chatbot.get_response(test_user, "你好")

        # 验证会话被创建并使用了正确的角色
        self.assertIn(test_user, self.chatbot.sessions)
        session = self.chatbot.sessions[test_user]
        self.assertGreater(len(session), 0)

        # 验证系统消息使用了正确的角色prompt
        system_message = session[0]
        self.assertEqual(system_message["role"], "system")
        self.assertIn("加藤惠", system_message["content"])  # 应该包含加藤惠的角色信息
        print("✅ 会话初始化角色应用测试通过")

    def test_memory_summary_with_persona(self):
        """测试记忆摘要的角色特定处理"""
        print("🧪 测试记忆摘要的角色特定处理...")

        test_user = "memory_test@example.com"

        # 设置用户角色
        self.persona_manager.set_user_persona(test_user, "Makise Kurisu")

        # 验证用户角色被正确设置
        user_persona = self.persona_manager.get_user_persona(test_user)
        self.assertEqual(user_persona, "Makise Kurisu")

        # 模拟通过get_response初始化的会话
        makise_kurisu_prompt = PERSONAS["Makise Kurisu"]["prompt"]
        self.chatbot.sessions[test_user] = [
            {"role": "system", "content": makise_kurisu_prompt},
            {"role": "user", "content": "你好", "timestamp": 1234567890},
            {"role": "assistant", "content": "你好啊，冈部", "timestamp": 1234567891}
        ]

        # 调试：检查用户角色和会话内容
        print(f"调试信息：用户ID: {test_user}")
        print(f"调试信息：用户角色: {self.persona_manager.get_user_persona(test_user)}")
        print(f"调试信息：会话数量: {len(self.chatbot.sessions[test_user])}")
        print(f"调试信息：系统消息内容预览: {self.chatbot.sessions[test_user][0]['content'][:100]}...")

        # 获取记忆摘要
        summary = self.chatbot.get_memory_summary(test_user)

        print(f"调试信息：记忆摘要内容: {summary}")

        # 验证摘要包含角色特定信息
        self.assertIsInstance(summary, str)
        if "目前还没有值得记录的数据" in summary:
            # 如果没有摘要，应该是角色特定的消息
            self.assertIn("牧濑红莉栖", summary)
        print("✅ 记忆摘要角色特定处理测试通过")

    def test_persona_switching_effect(self):
        """测试角色切换效果"""
        print("🧪 测试角色切换效果...")

        test_user = "switch_test@example.com"

        # 初始状态：使用默认角色
        initial_persona = self.persona_manager.get_user_persona(test_user)
        self.assertEqual(initial_persona, "AIgirl")

        # 切换到新角色
        self.persona_manager.set_user_persona(test_user, "Makise Kurisu")
        switched_persona = self.persona_manager.get_user_persona(test_user)
        self.assertEqual(switched_persona, "Makise Kurisu")

        # 验证角色配置不同
        initial_config = PERSONAS[initial_persona]
        switched_config = PERSONAS[switched_persona]

        self.assertNotEqual(initial_config["prompt"], switched_config["prompt"])
        self.assertNotEqual(
            initial_config["metadata"]["assistant_name"],
            switched_config["metadata"]["assistant_name"]
        )
        print("✅ 角色切换效果测试通过")

    def test_multiple_users_different_personas(self):
        """测试多用户不同角色"""
        print("🧪 测试多用户不同角色...")

        users_and_personas = [
            ("alice@example.com", "Makise Kurisu"),
            ("bob@example.com", "Kato Megumi"),
            ("charlie@example.com", "Itsuka Kotori")
        ]

        # 为每个用户设置不同角色
        for user, persona in users_and_personas:
            self.persona_manager.set_user_persona(user, persona)

        # 验证每个用户都有正确的角色
        for user, expected_persona in users_and_personas:
            actual_persona = self.persona_manager.get_user_persona(user)
            self.assertEqual(actual_persona, expected_persona, f"用户 {user} 角色设置不正确")

        # 验证用户隔离
        alice_persona = self.persona_manager.get_user_persona("alice@example.com")
        bob_persona = self.persona_manager.get_user_persona("bob@example.com")
        self.assertNotEqual(alice_persona, bob_persona)

        print("✅ 多用户不同角色测试通过")


class TestPersonaIntegrationWithMock(unittest.TestCase):
    """使用Mock的角色管理集成测试"""

    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.persona_file = os.path.join(self.temp_dir, "test_mock_personas.json")
        self.persona_manager = UserPersonaManager(self.persona_file)

    def tearDown(self):
        """测试后清理"""
        if os.path.exists(self.persona_file):
            os.remove(self.persona_file)
        os.rmdir(self.temp_dir)

    def test_persona_manager_with_chatbot_mock(self):
        """测试角色管理器与聊天机器人Mock集成"""
        print("🧪 测试角色管理器与聊天机器人Mock集成...")

        # 创建Mock聊天机器人
        mock_chatbot = Mock()
        mock_chatbot.sessions = {}
        mock_chatbot.reset_session = Mock()

        test_user = "mock_test@example.com"

        # 设置用户角色
        self.persona_manager.set_user_persona(test_user, "Makise Kurisu")

        # 模拟会话初始化逻辑
        user_persona_name = self.persona_manager.get_user_persona(test_user)
        user_persona = PERSONAS[user_persona_name]

        # 验证会使用正确的角色
        self.assertEqual(user_persona_name, "Makise Kurisu")
        self.assertEqual(user_persona["metadata"]["assistant_name"], "牧濑红莉栖")

        # 模拟会话创建
        session_content = user_persona["prompt"]
        mock_chatbot.sessions[test_user] = [{"role": "system", "content": session_content}]

        # 验证会话使用了正确的角色prompt
        session = mock_chatbot.sessions[test_user]
        self.assertEqual(session[0]["role"], "system")
        self.assertIn("牧濑红莉栖", session[0]["content"])

        print("✅ 角色管理器与聊天机器人Mock集成测试通过")


def run_all_tests():
    """运行所有测试"""
    print("🔗 开始用户角色管理集成测试")
    print("=" * 60)

    # 创建测试套件
    test_suite = unittest.TestLoader().loadTestsFromTestCase(TestPersonaIntegration)
    test_suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestPersonaIntegrationWithMock))

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)

    print("\n" + "=" * 60)
    if result.wasSuccessful():
        print("🎉 所有用户角色管理集成测试通过！")
        return True
    else:
        print("❌ 部分用户角色管理集成测试失败！")
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
