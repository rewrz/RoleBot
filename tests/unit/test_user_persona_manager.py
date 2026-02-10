#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
用户角色管理器单元测试
测试UserPersonaManager类的核心功能
"""

import sys
import os
import json
import tempfile
import unittest
from unittest.mock import patch, mock_open

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from user_persona_manager import UserPersonaManager


class TestUserPersonaManager(unittest.TestCase):
    """测试用户角色管理器核心功能"""

    def setUp(self):
        """测试前准备"""
        # 使用临时文件进行测试
        self.temp_dir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.temp_dir, "test_personas.json")

        # 初始化管理器
        self.manager = UserPersonaManager(self.test_file)

    def tearDown(self):
        """测试后清理"""
        # 清理临时文件
        if os.path.exists(self.test_file):
            os.remove(self.test_file)
        os.rmdir(self.temp_dir)

    def test_initialization(self):
        """测试初始化"""
        print("🧪 测试用户角色管理器初始化...")

        # 检查文件是否被创建
        self.assertTrue(os.path.exists(self.test_file))

        # 检查初始数据结构
        with open(self.test_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        self.assertIsInstance(data, dict)
        print("✅ 初始化测试通过")

    def test_get_user_persona_default(self):
        """测试获取用户默认角色"""
        print("🧪 测试获取用户默认角色...")

        # 测试不存在的用户应该返回默认角色
        persona = self.manager.get_user_persona("newuser@example.com")
        self.assertEqual(persona, "AIgirl")  # 默认角色
        print("✅ 获取用户默认角色测试通过")

    def test_set_user_persona(self):
        """测试设置用户角色"""
        print("🧪 测试设置用户角色...")

        # 设置用户角色
        result = self.manager.set_user_persona("test@example.com", "Makise Kurisu")
        self.assertTrue(result)

        # 验证角色被设置
        persona = self.manager.get_user_persona("test@example.com")
        self.assertEqual(persona, "Makise Kurisu")
        print("✅ 设置用户角色测试通过")

    def test_set_invalid_persona(self):
        """测试设置无效角色"""
        print("🧪 测试设置无效角色...")

        # 尝试设置不存在的角色
        result = self.manager.set_user_persona("test@example.com", "Invalid Persona")
        self.assertFalse(result)

        # 验证角色未被设置
        persona = self.manager.get_user_persona("test@example.com")
        self.assertEqual(persona, "AIgirl")  # 应该是默认角色
        print("✅ 设置无效角色测试通过")

    def test_reset_user_persona(self):
        """测试重置用户角色"""
        print("🧪 测试重置用户角色...")

        # 先设置用户角色
        self.manager.set_user_persona("test@example.com", "Makise Kurisu")
        persona_before = self.manager.get_user_persona("test@example.com")
        self.assertEqual(persona_before, "Makise Kurisu")

        # 重置用户角色
        self.manager.reset_user_persona("test@example.com")

        # 验证角色被重置为默认
        persona_after = self.manager.get_user_persona("test@example.com")
        self.assertEqual(persona_after, "AIgirl")
        print("✅ 重置用户角色测试通过")

    def test_get_user_persona_info(self):
        """测试获取用户角色信息"""
        print("🧪 测试获取用户角色信息...")

        # 设置用户角色
        self.manager.set_user_persona("test@example.com", "Makise Kurisu")

        # 获取角色信息
        info = self.manager.get_user_persona_info("test@example.com")

        # 验证信息结构
        self.assertIsInstance(info, dict)
        self.assertIn("persona_name", info)
        self.assertIn("assistant_name", info)
        self.assertIn("user_name", info)
        self.assertIn("is_default", info)

        # 验证具体信息
        self.assertEqual(info["persona_name"], "Makise Kurisu")
        self.assertEqual(info["assistant_name"], "牧濑红莉栖")
        self.assertEqual(info["user_name"], "冈部")
        self.assertFalse(info["is_default"])  # 不是默认角色
        print("✅ 获取用户角色信息测试通过")

    def test_get_all_personas(self):
        """测试获取所有角色"""
        print("🧪 测试获取所有角色...")

        # 获取所有角色
        all_personas = self.manager.get_all_personas()

        # 验证返回类型
        self.assertIsInstance(all_personas, list)

        # 验证包含默认角色
        persona_names = [p["name"] for p in all_personas]
        self.assertIn("Itsuka Kotori", persona_names)
        self.assertIn("Makise Kurisu", persona_names)
        self.assertIn("Kato Megumi", persona_names)

        # 验证默认角色标记
        default_personas = [p for p in all_personas if p["is_default"]]
        self.assertEqual(len(default_personas), 1)
        self.assertEqual(default_personas[0]["name"], "AIgirl")
        print("✅ 获取所有角色测试通过")

    def test_multiple_users_isolation(self):
        """测试多用户数据隔离"""
        print("🧪 测试多用户数据隔离...")

        # 为多个用户设置不同角色
        self.manager.set_user_persona("user1@example.com", "Makise Kurisu")
        self.manager.set_user_persona("user2@example.com", "Kato Megumi")
        self.manager.set_user_persona("user3@example.com", "Itsuka Kotori")

        # 验证每个用户都有正确的角色
        self.assertEqual(self.manager.get_user_persona("user1@example.com"), "Makise Kurisu")
        self.assertEqual(self.manager.get_user_persona("user2@example.com"), "Kato Megumi")
        self.assertEqual(self.manager.get_user_persona("user3@example.com"), "Itsuka Kotori")

        # 验证用户4（未设置）使用默认角色
        self.assertEqual(self.manager.get_user_persona("user4@example.com"), "AIgirl")
        print("✅ 多用户数据隔离测试通过")

    def test_persistence(self):
        """测试数据持久化"""
        print("🧪 测试数据持久化...")

        # 设置用户角色
        self.manager.set_user_persona("test@example.com", "Makise Kurisu")

        # 创建新的管理器实例（模拟重启）
        new_manager = UserPersonaManager(self.test_file)

        # 验证数据被持久化
        persona = new_manager.get_user_persona("test@example.com")
        self.assertEqual(persona, "Makise Kurisu")
        print("✅ 数据持久化测试通过")

    def test_get_users_count(self):
        """测试获取用户数量"""
        print("🧪 测试获取用户数量...")

        # 初始状态
        count = self.manager.get_users_count()
        self.assertEqual(count, 0)

        # 添加用户角色
        self.manager.set_user_persona("user1@example.com", "Makise Kurisu")
        self.manager.set_user_persona("user2@example.com", "Kato Megumi")

        # 验证用户数量
        count = self.manager.get_users_count()
        self.assertEqual(count, 2)

        # 重置一个用户角色
        self.manager.reset_user_persona("user1@example.com")

        # 验证用户数量减少
        count = self.manager.get_users_count()
        self.assertEqual(count, 1)
        print("✅ 获取用户数量测试通过")

    def test_cleanup_user_persona(self):
        """测试清理用户角色"""
        print("🧪 测试清理用户角色...")

        # 设置用户角色
        self.manager.set_user_persona("test@example.com", "Makise Kurisu")
        self.assertEqual(self.manager.get_users_count(), 1)

        # 清理用户角色
        self.manager.cleanup_user_persona("test@example.com")

        # 验证用户数量为0
        self.assertEqual(self.manager.get_users_count(), 0)
        print("✅ 清理用户角色测试通过")


class TestPersonaManagerEdgeCases(unittest.TestCase):
    """测试用户角色管理器的边界情况"""

    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.temp_dir, "test_edge_cases.json")
        self.manager = UserPersonaManager(self.test_file)

    def tearDown(self):
        """测试后清理"""
        if os.path.exists(self.test_file):
            os.remove(self.test_file)
        os.rmdir(self.temp_dir)

    def test_empty_file_handling(self):
        """测试空文件处理"""
        print("🧪 测试空文件处理...")

        # 删除文件内容
        with open(self.test_file, 'w', encoding='utf-8') as f:
            f.write("")

        # 创建新的管理器实例
        new_manager = UserPersonaManager(self.test_file)

        # 验证能正常处理空文件
        persona = new_manager.get_user_persona("test@example.com")
        self.assertEqual(persona, "AIgirl")
        print("✅ 空文件处理测试通过")

    def test_corrupted_file_handling(self):
        """测试损坏文件处理"""
        print("🧪 测试损坏文件处理...")

        # 写入无效JSON
        with open(self.test_file, 'w', encoding='utf-8') as f:
            f.write("invalid json content")

        # 创建新的管理器实例
        new_manager = UserPersonaManager(self.test_file)

        # 验证能正常处理损坏文件
        persona = new_manager.get_user_persona("test@example.com")
        self.assertEqual(persona, "AIgirl")
        print("✅ 损坏文件处理测试通过")

    def test_special_characters_in_user_id(self):
        """测试用户ID中的特殊字符"""
        print("🧪 测试用户ID中的特殊字符...")

        # 测试包含特殊字符的用户ID
        special_user_ids = [
            "user+tag@example.com",
            "user_name@example.com",
            "user-name@example.com",
            "user.name@example.com"
        ]

        for user_id in special_user_ids:
            # 设置角色
            result = self.manager.set_user_persona(user_id, "Makise Kurisu")
            self.assertTrue(result, f"设置角色失败: {user_id}")

            # 获取角色
            persona = self.manager.get_user_persona(user_id)
            self.assertEqual(persona, "Makise Kurisu", f"获取角色失败: {user_id}")

        print("✅ 特殊字符用户ID测试通过")


def run_all_tests():
    """运行所有测试"""
    print("🎭 开始用户角色管理器单元测试")
    print("=" * 60)

    # 创建测试套件
    test_suite = unittest.TestLoader().loadTestsFromTestCase(TestUserPersonaManager)
    test_suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestPersonaManagerEdgeCases))

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)

    print("\n" + "=" * 60)
    if result.wasSuccessful():
        print("🎉 所有用户角色管理器测试通过！")
        return True
    else:
        print("❌ 部分用户角色管理器测试失败！")
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
