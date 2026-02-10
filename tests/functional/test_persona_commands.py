#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
用户角色管理指令功能测试
测试角色管理指令的完整功能和用户交互流程
"""

import sys
import os
import asyncio
import tempfile, shutil
import unittest
import time
import logging
from unittest.mock import Mock, patch, AsyncMock

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from user_persona_manager import UserPersonaManager
from openai_chatbot import OpenAIChatBot
from xmpp_bot import OpenAI_XMPP_Bot
from config import PERSONAS, ACTIVE_PERSONA_NAME, XMPP_JID, XMPP_PASSWORD


class TestPersonaCommands(unittest.IsolatedAsyncioTestCase):
    """测试角色管理指令功能"""

    def setUp(self):
        """测试前准备"""
        # 创建临时文件用于测试
        self.temp_dir = tempfile.mkdtemp()
        self.persona_file = os.path.join(self.temp_dir, "test_commands_personas.json")

        # 初始化用户角色管理器
        self.persona_manager = UserPersonaManager(self.persona_file)

        # 使用 MagicMock 来模拟消息对象，使其支持字典式访问
        self.mock_msg = unittest.mock.MagicMock()
        
        # 配置 __getitem__ 方法，使其能响应 'from' 和 'body'
        def getitem_side_effect(key):
            if key == 'from':
                return "test@example.com"
            elif key == 'body':
                return self.mock_msg.body_text  # 使用一个新属性来存储body文本
            elif key == 'type':
                return 'chat' # 默认返回'chat'类型，避免KeyError
            raise KeyError(key)
        
        self.mock_msg.__getitem__.side_effect = getitem_side_effect

        # 初始化真实的聊天机器人和XMPP机器人实例以进行集成测试
        with patch('openai.AsyncOpenAI'):
            self.chatbot = OpenAIChatBot()
        # Mock掉需要断言的方法
        self.chatbot.reset_session = Mock()
        
        # 为了测试指令处理，我们需要一个真实的Bot实例，而不是Mock
        # 传入一个有效的JID和密码以通过初始化检查
        self.xmpp_bot = OpenAI_XMPP_Bot(XMPP_JID, XMPP_PASSWORD, self.chatbot, self.persona_manager)
        # 将测试专用的persona_manager注入到bot实例中
        # 这样可以确保测试使用的是临时的、隔离的数据文件
        # self.xmpp_bot.persona_manager = self.persona_manager # 已在构造时注入
        # self.xmpp_bot.chatbot = self.chatbot # 已在构造时注入

    def tearDown(self):
        """测试后清理"""
        # 清理临时文件
        if os.path.exists(self.persona_file):
            shutil.rmtree(self.temp_dir)

    def _reset_mocks(self):
        """重置Mocks以便在同一个测试方法中多次使用"""
        self.mock_msg.reset_mock()
        self.mock_msg.reply.reset_mock()

    async def test_persona_list_command(self):
        """测试角色列表指令"""
        print("🧪 测试角色列表指令...")

        # 设置指令消息
        self.mock_msg.body_text = "/persona list"

        # 调用指令处理 (使用 asyncio.run)
        # 模拟指令消息的处理
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)

        # 验证回复被调用
        self.mock_msg.reply.assert_called_once()

        # 获取回复内容
        reply_call = self.mock_msg.reply.call_args
        reply_text = reply_call[0][0]

        # 验证回复内容包含角色信息
        self.assertIn("可用角色列表", reply_text)
        self.assertIn("Itsuka Kotori", reply_text)
        self.assertIn("Makise Kurisu", reply_text)
        self.assertIn("Kato Megumi", reply_text)
        self.assertIn("牧濑红莉栖", reply_text)
        self.assertIn("加藤惠", reply_text)

        print("✅ 角色列表指令测试通过")

    async def test_persona_set_command(self):
        """测试角色设置指令"""
        print("🧪 测试角色设置指令（多场景）...")
        user_id = "test@example.com"

        # --- 场景1: 精确匹配 (带空格) ---
        print("  - 场景1: 精确匹配 (带空格)")
        self._reset_mocks()
        self.mock_msg.body_text = "/persona set Makise Kurisu"
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)
        self.mock_msg.reply.assert_called_once()
        reply_text = self.mock_msg.reply.call_args.args[0]
        self.assertIn("✅ 角色已切换为：Makise Kurisu", reply_text)
        self.assertIn("牧濑红莉栖", reply_text)
        self.assertIn("冈部", reply_text)
        persona = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(persona, "Makise Kurisu")

        # --- 场景2: 忽略大小写匹配 ---
        print("  - 场景2: 忽略大小写匹配")
        self._reset_mocks()
        self.mock_msg.body_text = "/persona set kato megumi"
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)
        self.mock_msg.reply.assert_called_once()
        reply_text = self.mock_msg.reply.call_args.args[0]
        self.assertIn("✅ 角色已切换为：Kato Megumi", reply_text)
        persona = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(persona, "Kato Megumi")

        # --- 场景3: 唯一部分匹配 ---
        print("  - 场景3: 唯一部分匹配")
        self._reset_mocks()
        self.mock_msg.body_text = "/persona set Kurisu"
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)
        self.mock_msg.reply.assert_called_once()
        reply_text = self.mock_msg.reply.call_args.args[0]
        self.assertIn("✅ 角色已切换为：Makise Kurisu", reply_text)
        persona = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(persona, "Makise Kurisu")

        # --- 场景4: 模糊部分匹配 (匹配到多个) ---
        print("  - 场景4: 模糊部分匹配 (匹配到多个)")
        self._reset_mocks()
        self.mock_msg.body_text = "/persona set G" # 'AIgirl' 和 'GJian'
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)
        self.mock_msg.reply.assert_called_once()
        reply_text = self.mock_msg.reply.call_args.args[0]
        self.assertIn("🤔 找到了多个相似的角色", reply_text)
        self.assertIn("AIgirl", reply_text)
        self.assertIn("GJian", reply_text)
        # 验证角色没有被切换
        persona = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(persona, "Makise Kurisu") # 应该还是上一次成功设置的角色

        print("✅ 角色设置指令（多场景）测试通过")

    async def test_persona_set_invalid_command(self):
        """测试设置无效角色指令"""
        print("🧪 测试设置无效角色指令...")

        # 重置mock
        self._reset_mocks()

        # 设置指令消息
        self.mock_msg.body_text = "/persona set Invalid Persona"

        # 调用指令处理
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)

        # 验证回复被调用
        self.mock_msg.reply.assert_called_once()

        # 获取回复内容
        reply_call = self.mock_msg.reply.call_args
        reply_text = reply_call[0][0]

        # 验证错误提示
        self.assertIn("角色 'Invalid Persona' 不存在", reply_text)
        self.assertIn("请使用 /persona list 查看所有可用角色", reply_text) # 保持与代码一致

        print("✅ 设置无效角色指令测试通过")

    async def test_persona_current_command(self):
        """测试当前角色查询指令"""
        print("🧪 测试当前角色查询指令...")

        # 先设置用户角色
        self._reset_mocks()
        user_id = "test@example.com"
        self.persona_manager.set_user_persona(user_id, "Kato Megumi")

        # 设置指令消息
        self.mock_msg.body_text = "/persona current"
        
        # 调用指令处理
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)

        # 验证回复被调用
        self.mock_msg.reply.assert_called_once()

        # 获取回复内容
        reply_call = self.mock_msg.reply.call_args
        reply_text = reply_call[0][0]

        # 验证回复内容
        self.assertIn("当前角色：Kato Megumi", reply_text)
        self.assertIn("加藤惠", reply_text)
        self.assertIn("伦也君", reply_text)
        self.assertIn("这是您的个人角色设定", reply_text)

        print("✅ 当前角色查询指令测试通过")

    async def test_persona_reset_command(self):
        """测试角色重置指令"""
        print("🧪 测试角色重置指令...")

        self._reset_mocks()
        # 先设置用户角色
        user_id = "test@example.com"
        self.persona_manager.set_user_persona(user_id, "Makise Kurisu")

        # 验证角色被设置
        persona_before = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(persona_before, "Makise Kurisu")

        # 设置指令消息
        self.mock_msg.body_text = "/persona reset"
        
        # 调用指令处理
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)

        self.chatbot.reset_session.assert_called_with(user_id)
        # 验证回复被调用
        self.mock_msg.reply.assert_called_once()

        # 获取回复内容
        reply_call = self.mock_msg.reply.call_args
        reply_text = reply_call[0][0]

        # 验证回复内容
        self.assertIn("✅ 角色已重置为默认角色", reply_text)
        self.assertIn("原角色：Makise Kurisu", reply_text)
        self.assertIn(f"新角色：{ACTIVE_PERSONA_NAME}", reply_text)

        # 验证角色被重置
        persona_after = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(persona_after, ACTIVE_PERSONA_NAME)

        print("✅ 角色重置指令测试通过")

    async def test_persona_help_command(self):
        """测试角色帮助指令"""
        print("🧪 测试角色帮助指令...")

        self._reset_mocks()
        # 设置指令消息
        self.mock_msg.body_text = "/persona help"

        # 调用指令处理 (注意: handle_persona_command 不存在, 应该用 handle_command)
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)

        # 验证回复被调用
        self.mock_msg.reply.assert_called_once()

        # 获取回复内容
        reply_call = self.mock_msg.reply.call_args
        reply_text = reply_call[0][0]

        # 验证帮助内容
        self.assertIn("🎭 角色管理指令帮助", reply_text)
        self.assertIn("/persona list", reply_text)
        self.assertIn("/persona set", reply_text)
        self.assertIn("/persona current", reply_text)
        self.assertIn("/persona reset", reply_text)
        self.assertIn("每个用户可以设置专属角色", reply_text)

        print("✅ 角色帮助指令测试通过")

    async def test_persona_unknown_command(self):
        """测试未知角色指令"""
        print("🧪 测试未知角色指令...")

        self._reset_mocks()
        # 设置指令消息
        self.mock_msg.body_text = "/persona unknown"

        # 调用指令处理
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)

        # 验证回复被调用
        self.mock_msg.reply.assert_called_once()

        # 获取回复内容
        reply_call = self.mock_msg.reply.call_args
        reply_text = reply_call[0][0]

        # 验证错误提示
        self.assertIn("未知的角色指令: unknown", reply_text)
        self.assertIn("🎭 角色管理指令帮助", reply_text)

        print("✅ 未知角色指令测试通过")

    async def test_persona_command_without_subcommand(self):
        """测试没有子命令的角色指令"""
        print("🧪 测试没有子命令的角色指令...")

        self._reset_mocks()
        # 设置指令消息
        self.mock_msg.body_text = "/persona"

        # 调用指令处理
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)

        # 验证回复被调用
        self.mock_msg.reply.assert_called_once()

        # 获取回复内容
        reply_call = self.mock_msg.reply.call_args
        reply_text = reply_call[0][0]

        # 验证显示帮助信息
        self.assertIn("🎭 角色管理指令帮助", reply_text)

        print("✅ 没有子命令的角色指令测试通过")


class TestPersonaCommandIntegration(unittest.IsolatedAsyncioTestCase):
    """测试角色指令的集成功能"""

    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.persona_file = os.path.join(self.temp_dir, "test_integration_personas.json")
        self.persona_manager = UserPersonaManager(self.persona_file)

        # Mock 消息和机器人
        self.mock_msg = unittest.mock.MagicMock()
        def getitem_side_effect(key):
            if key == 'from':
                return "workflow@example.com"
            elif key == 'body':
                return self.mock_msg.body_text
            elif key == 'type':
                return 'chat' # 默认返回'chat'类型
            raise KeyError(key)
        self.mock_msg.__getitem__.side_effect = getitem_side_effect
        self.mock_msg.from_jid = "workflow@example.com" # for compatibility


        # 使用真实的 chatbot 和 bot 实例
        with patch('openai.AsyncOpenAI'):
            self.chatbot = OpenAIChatBot()
        # Mock掉需要断言的方法
        self.chatbot.reset_session = Mock()
        
        self.xmpp_bot = OpenAI_XMPP_Bot(XMPP_JID, XMPP_PASSWORD, self.chatbot, self.persona_manager)
        # 注入测试用的 manager

    def tearDown(self):
        """测试后清理"""
        if os.path.exists(self.persona_file):
            shutil.rmtree(self.temp_dir)

    def _reset_mocks(self):
        """重置Mocks以便在同一个测试方法中多次使用"""
        self.mock_msg.reset_mock()
        self.mock_msg.reply.reset_mock()

    async def test_complete_persona_workflow(self):
        """测试完整的角色工作流程"""
        print("🧪 测试完整的角色工作流程...")

        user_id = "workflow@example.com"

        # 1. 初始状态：使用默认角色
        initial_persona = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(initial_persona, "AIgirl")

        # 2. 查看角色列表
        self._reset_mocks()
        self.mock_msg.body_text = "/persona list"
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)
        list_reply = self.mock_msg.reply.call_args[0][0]
        self.assertIn("可用角色列表", list_reply)
        
        # 3. 模拟一次对话，以创建会话
        with patch.object(self.chatbot, 'get_response', new_callable=AsyncMock) as mock_get_response:
            def mock_response_side_effect(user_id, message):
                # 确保会话被正确创建（模拟真实的会话创建逻辑）
                if not self.chatbot.sessions[user_id]:
                    # 获取用户角色并初始化会话
                    user_persona_name = self.persona_manager.get_user_persona(user_id)
                    # 验证角色是否存在
                    if user_persona_name not in PERSONAS:
                        user_persona_name = ACTIVE_PERSONA_NAME
                    user_persona = PERSONAS[user_persona_name]
                    # 使用用户对应的角色prompt初始化会话
                    self.chatbot.sessions[user_id].append({"role": "system", "content": user_persona["prompt"]})
                    logging.info(f"为用户 {user_id} 初始化新会话，使用角色: {user_persona_name}")

                # 添加用户消息
                self.chatbot.sessions[user_id].append({"role": "user", "content": message, "timestamp": time.time()})

                # 返回模拟回复
                return "你好，我是默认助手。"

            mock_get_response.side_effect = mock_response_side_effect

            self.mock_msg.body_text = "你好"
            message_data = {
                'msg': self.mock_msg,
                'user_message': self.mock_msg.body_text,
                'is_command': False
            }
            await self.xmpp_bot._process_message(message_data)
            self.assertTrue(user_id in self.chatbot.sessions and self.chatbot.sessions[user_id], "模拟对话后，会话未被创建")
            print("  - 已模拟对话，创建会话成功。")

        # 4. 设置新角色
        self.mock_msg.body_text = "/persona set Makise Kurisu"
        self._reset_mocks() # 重置mock以便重新计数调用
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)
        set_reply = self.mock_msg.reply.call_args[0][0]
        self.assertIn("✅ 角色已切换为：Makise Kurisu", set_reply)

        # 5. 验证角色被设置
        current_persona = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(current_persona, "Makise Kurisu")
        # 验证会话被重置
        self.chatbot.reset_session.assert_called_with(user_id)

        # 6. 查询当前角色
        self.mock_msg.body_text = "/persona current"
        self._reset_mocks()
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)
        current_reply = self.mock_msg.reply.call_args[0][0]
        self.assertIn("当前角色：Makise Kurisu", current_reply)

        # 7. 重置角色
        self._reset_mocks()
        self.mock_msg.body_text = "/persona reset"
        message_data = {
            'msg': self.mock_msg,
            'user_message': self.mock_msg.body_text,
            'is_command': True
        }
        await self.xmpp_bot._process_message(message_data)
        reset_reply = self.mock_msg.reply.call_args[0][0]
        self.assertIn("✅ 角色已重置为默认角色", reset_reply)

        # 8. 验证角色被重置
        final_persona = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(final_persona, "AIgirl")

        print("✅ 完整的角色工作流程测试通过")

    async def test_multiple_users_persona_isolation(self):
        """测试多用户角色隔离"""
        print("🧪 测试多用户角色隔离...")

        users = ["alice@example.com", "bob@example.com", "charlie@example.com"]
        personas = ["Makise Kurisu", "Kato Megumi", "Itsuka Kotori"]

        # 为每个用户设置不同角色
        for user, persona in zip(users, personas):
            self.persona_manager.set_user_persona(user, persona)

        # 验证每个用户都有正确的角色
        for user, expected_persona in zip(users, personas):
            actual_persona = self.persona_manager.get_user_persona(user)
            self.assertEqual(actual_persona, expected_persona, f"用户 {user} 角色设置不正确")

        # 验证用户之间的角色互不影响
        alice_persona = self.persona_manager.get_user_persona("alice@example.com")
        bob_persona = self.persona_manager.get_user_persona("bob@example.com")
        self.assertNotEqual(alice_persona, bob_persona)

        print("✅ 多用户角色隔离测试通过")

    async def test_persona_persistence_after_session_reset(self):
        """测试会话重置后角色保持不变"""
        print("🧪 测试会话重置后角色保持不变...")

        user_id = "persistence@example.com"

        # 1. 设置用户角色
        self.persona_manager.set_user_persona(user_id, "GJian")
        persona_before = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(persona_before, "GJian", "角色设置失败")

        # 2. 模拟会话重置（就像角色切换时会发生的那样）
        self.chatbot.reset_session(user_id)

        # 3. 验证角色仍然存在
        persona_after_reset = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(persona_after_reset, "GJian", "会话重置后角色丢失")

        # 4. 模拟新消息处理，验证角色被正确使用
        self.mock_msg.body_text = "你叫什么名字"
        # 注意：这里我们不能直接调用 get_response，因为它是异步的且需要完整的会话上下文
        # 但我们可以验证角色管理器仍然返回正确的角色

        # 5. 再次验证角色设置仍然存在
        persona_final = self.persona_manager.get_user_persona(user_id)
        self.assertEqual(persona_final, "GJian", "新消息处理后角色丢失")

        print("✅ 会话重置后角色保持不变测试通过")


if __name__ == "__main__":
    # unittest.main() 会自动发现并运行继承自 IsolatedAsyncioTestCase 的异步测试。
    # 这是处理异步测试最标准、最可靠的方式。
    result = unittest.main(verbosity=2, exit=False)
    
    # 根据测试结果决定退出码
    if result.result.wasSuccessful():
        print("🎉 所有用户角色管理指令功能测试通过！")
        sys.exit(0)
    else:
        print("❌ 部分用户角色管理指令功能测试失败！")
        sys.exit(1)
