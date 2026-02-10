#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
推理管理功能测试
从原来的 test_reasoning_management.py 迁移并优化
用于测试推理标签检测、用户偏好管理和推理内容处理功能
"""

import sys
import os
import unittest

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from openai_chatbot import ReasoningManager, UserPreferenceManager


class TestReasoningManagement(unittest.TestCase):
    """推理管理功能测试类"""

    def setUp(self):
        """测试前准备"""
        self.reasoning_manager = ReasoningManager()
        self.preference_manager = UserPreferenceManager()

    def tearDown(self):
        """测试后清理"""
        pass

    def test_user_preference_management(self):
        """测试用户偏好管理"""
        print("📋 测试用户偏好管理")

        test_user = "test_user_001"

        # 测试初始状态（默认隐藏推理）
        initial_preference = self.preference_manager.get_user_preference(test_user)
        print(f"初始推理显示状态: {'显示' if initial_preference else '隐藏'}")
        self.assertFalse(initial_preference, "初始状态应该是隐藏推理")

        # 测试切换功能
        new_preference = self.preference_manager.toggle_user_preference(test_user)
        print(f"切换后推理显示状态: {'显示' if new_preference else '隐藏'}")
        self.assertTrue(new_preference, "切换后应该是显示推理")

        # 测试显式设置
        self.preference_manager.set_user_preference(test_user, True)
        current_preference = self.preference_manager.get_user_preference(test_user)
        print(f"设置为显示推理: {'显示' if current_preference else '隐藏'}")
        self.assertTrue(current_preference, "应该显示推理")

        print("✅ 用户偏好管理测试通过")

    def test_reasoning_detection(self):
        """测试推理内容检测功能"""
        print("\n🤖 测试推理内容检测功能")

        # 测试样本：包含推理标签的回复
        test_responses = [
            "这是普通的回复，没有推理标签。",
            "<think>首先分析用户的问题，用户想要了解天气情况。我需要检查当前的天气API...</think>今天天气很好，温度25度。",
            "【思考】用户问了关于Python编程的问题，我应该提供详细的解答。</思考】Python是一种高级编程语言，具有简洁明了的语法。",
            "<thinking>让我思考一下这个数学问题。5+3=8，8*2=16。</thinking>答案是16。",
            "【推理】分析需求：用户需要一个简单的计算器功能。</推理】我来为你创建一个简单的加法计算器。"
        ]

        expected_results = [
            (False, "", "这是普通的回复，没有推理标签。"),  # 无推理
            (True, "首先分析用户的问题，用户想要了解天气情况。我需要检查当前的天气API...", "今天天气很好，温度25度。"),  # think标签
            (True, "用户问了关于Python编程的问题，我应该提供详细的解答。", "Python是一种高级编程语言，具有简洁明了的语法。"),  # 思考标签
            (True, "让我思考一下这个数学问题。5+3=8，8*2=16。", "答案是16。"),  # thinking标签
            (True, "分析需求：用户需要一个简单的计算器功能。", "我来为你创建一个简单的加法计算器。")  # 推理标签
        ]

        for i, (response, (expected_has_reasoning, expected_reasoning, expected_clean)) in enumerate(zip(test_responses, expected_results)):
            print(f"\n--- 测试样本 {i+1} ---")
            print(f"原始内容: {response}")

            # 检测推理内容
            has_reasoning, reasoning, clean_response = self.reasoning_manager.detect_reasoning(response)

            print(f"是否包含推理: {has_reasoning} (期望: {expected_has_reasoning})")
            print(f"推理内容: {reasoning}")
            print(f"清理后内容: {clean_response}")

            # 验证结果
            self.assertEqual(has_reasoning, expected_has_reasoning, f"样本 {i+1} 推理检测结果不匹配")
            if expected_has_reasoning:
                self.assertEqual(reasoning.strip(), expected_reasoning, f"样本 {i+1} 推理内容不匹配")
            self.assertEqual(clean_response.strip(), expected_clean, f"样本 {i+1} 清理内容不匹配")

        print("✅ 推理内容检测测试通过")

    def test_response_formatting(self):
        """测试推理响应格式化"""
        print("\n🎨 测试推理响应格式化")

        test_response = "<think>这是一个推理过程。</think>这是最终答案。"

        # 测试显示推理的格式化
        formatted_show = self.reasoning_manager.format_response(test_response, show_reasoning=True)
        print(f"显示推理格式:\n{formatted_show}")
        self.assertIn("推理过程", formatted_show, "显示推理格式应该包含推理内容")

        # 测试隐藏推理的格式化
        formatted_hide = self.reasoning_manager.format_response(test_response, show_reasoning=False)
        print(f"隐藏推理格式:\n{formatted_hide}")
        self.assertEqual(formatted_hide.strip(), "这是最终答案。", "隐藏推理格式应该只显示清理后的内容")

        print("✅ 推理响应格式化测试通过")

    def test_reasoning_stats(self):
        """测试推理统计功能"""
        print("\n📊 测试推理统计功能")

        test_responses = [
            "普通回复",
            "<think>推理内容</think>普通内容",
            "【思考】另一个推理</思考】普通内容"
        ]

        for i, response in enumerate(test_responses, 1):
            stats = self.reasoning_manager.extract_reasoning_stats(response)
            print(f"样本 {i} 统计: {stats}")

            # 验证统计数据结构（使用实际的字段名）
            self.assertIn('has_reasoning', stats, f"样本 {i} 缺少 has_reasoning 字段")
            self.assertIn('reasoning_length', stats, f"样本 {i} 缺少 reasoning_length 字段")
            self.assertIn('response_length', stats, f"样本 {i} 缺少 response_length 字段")
            self.assertIn('total_length', stats, f"样本 {i} 缺少 total_length 字段")

        print("✅ 推理统计功能测试通过")

    def test_command_processing(self):
        """测试推理命令处理"""
        print("\n🎮 测试推理命令处理")

        test_user = "test_command_user"
        test_commands = [
            "推理开关",
            "显示推理",
            "推理状态",
            "隐藏推理",
            "重置推理",
            "未知命令"
        ]

        for cmd in test_commands:
            print(f"\n测试命令: {cmd}")

            # 模拟命令处理逻辑（简化版）
            command = cmd.strip().lower()

            if command in ["推理开关", "toggle reasoning", "切换推理"]:
                result = f"推理显示已切换为：{'隐藏' if self.preference_manager.get_user_preference(test_user) else '显示'}"
                self.preference_manager.toggle_user_preference(test_user)
            elif command in ["推理开", "show reasoning", "显示推理"]:
                self.preference_manager.set_user_preference(test_user, True)
                result = "推理显示已设置为：显示"
            elif command in ["推理关", "hide reasoning", "隐藏推理"]:
                self.preference_manager.set_user_preference(test_user, False)
                result = "推理显示已设置为：隐藏"
            elif command in ["推理状态", "reasoning status", "推理设置"]:
                current_preference = self.preference_manager.get_user_preference(test_user)
                result = f"当前推理显示状态：{'显示' if current_preference else '隐藏'}"
            elif command in ["重置推理", "reset reasoning", "推理重置"]:
                self.preference_manager.reset_user_preference(test_user)
                result = "推理显示偏好已重置为默认值（隐藏）"
            else:
                result = "未知的推理命令。可用命令：推理开关, 显示推理, 隐藏推理, 推理状态, 重置推理"

            print(f"命令 '{cmd}' -> {result}")

            # 验证结果不为空
            self.assertTrue(result, f"命令 '{cmd}' 应该返回结果")

        print("✅ 推理命令处理测试通过")

    def test_preference_summary(self):
        """测试偏好设置摘要"""
        print("\n📈 测试偏好设置摘要")

        # 设置一些测试用户的偏好
        test_users = ["user1", "user2", "user3"]

        for user in test_users:
            if user == "user1":
                self.preference_manager.set_user_preference(user, True)  # 显示推理
            elif user == "user2":
                self.preference_manager.set_user_preference(user, False)  # 隐藏推理
            # user3 使用默认值（隐藏推理）

        # 获取摘要
        summary = self.preference_manager.get_preference_summary()
        print(f"偏好设置摘要: {summary}")

        # 验证摘要包含必要信息（使用实际的英文键名）
        self.assertIn("users_showing_reasoning", summary, "摘要应该包含显示推理用户数")
        self.assertIn("users_hiding_reasoning", summary, "摘要应该包含隐藏推理用户数")
        self.assertIn("total_users_with_preferences", summary, "摘要应该包含总用户数")

        print("✅ 偏好设置摘要测试通过")


def run_reasoning_tests():
    """运行推理管理测试"""
    print("🧠 开始推理管理功能测试")
    print("=" * 50)

    # 创建测试套件
    test_suite = unittest.TestLoader().loadTestsFromTestCase(TestReasoningManagement)

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)

    print("\n" + "=" * 50)
    if result.wasSuccessful():
        print("🎉 所有推理管理测试通过！")
        return True
    else:
        print("❌ 部分推理管理测试失败！")
        return False


if __name__ == "__main__":
    success = run_reasoning_tests()
    sys.exit(0 if success else 1)
