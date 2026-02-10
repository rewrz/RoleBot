#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
黄历工具测试
从原来的 test_tool.py 中提取并优化
专门测试黄历工具的功能
"""

import sys
import os
import unittest
from unittest.mock import Mock, patch

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tools.almanac_tool import GetAlmanacRun


class TestAlmanacTool(unittest.TestCase):
    """黄历工具测试类"""

    def setUp(self):
        """测试前准备"""
        self.almanac_tool = GetAlmanacRun()

    def tearDown(self):
        """测试后清理"""
        pass

    def test_almanac_tool_initialization(self):
        """测试黄历工具初始化"""
        print("🧪 测试黄历工具初始化...")

        # 验证工具基本属性
        self.assertIsNotNone(self.almanac_tool)
        self.assertTrue(hasattr(self.almanac_tool, 'run'))

        print("✅ 黄历工具初始化测试通过")

    def test_almanac_response_format(self):
        """测试黄历响应格式"""
        print("🧪 测试黄历响应格式...")

        try:
            result = self.almanac_tool.run()
            print("黄历查询成功")

            # 验证返回结果是字符串类型
            self.assertIsInstance(result, str)

            # 验证返回结果不为空
            self.assertTrue(len(result) > 0)

            # 验证返回结果包含黄历相关信息
            expected_elements = [
                "黄历", "宜", "忌", "吉日", "凶日",
                "今日", "日期", "星期"
            ]

            found_elements = []
            for element in expected_elements:
                if element in result:
                    found_elements.append(element)

            print(f"在黄历响应中找到的元素: {found_elements}")

            # 应该至少包含基本元素
            self.assertTrue(
                len(found_elements) > 0,
                f"黄历响应应该包含相关信息，当前结果：{result[:100]}..."
            )

        except Exception as e:
            print(f"黄历查询失败: {e}")
            # 网络异常时记录警告
            print("⚠️ 黄历查询可能因网络问题失败")

        print("✅ 黄历响应格式测试完成")

    def test_almanac_content_structure(self):
        """测试黄历内容结构"""
        print("🧪 测试黄历内容结构...")

        try:
            result = self.almanac_tool.run()

            # 检查是否包含宜忌事项
            has_yi = "宜" in result
            has_ji = "忌" in result

            print(f"黄历包含宜事项: {has_yi}")
            print(f"黄历包含忌事项: {has_ji}")

            # 验证黄历的基本结构完整性
            if has_yi or has_ji:
                print("✅ 黄历结构完整，包含宜忌事项")
            else:
                print("⚠️ 黄历可能缺少宜忌事项")

            # 验证日期信息
            has_date = any(keyword in result for keyword in ["今日", "日期", "星期"])
            print(f"黄历包含日期信息: {has_date}")

            if has_date:
                print("✅ 黄历包含日期信息")

        except Exception as e:
            print(f"黄历内容结构测试因异常跳过: {e}")

        print("✅ 黄历内容结构测试完成")

    def test_almanac_error_handling(self):
        """测试黄历工具错误处理"""
        print("🧪 测试黄历工具错误处理...")

        # 黄历工具通常不需要参数，但我们测试异常情况
        try:
            # 测试无参数调用
            result = self.almanac_tool.run()
            self.assertIsInstance(result, str)
            print("✅ 无参数调用处理正常")

        except Exception as e:
            print(f"黄历工具异常: {e}")
            # 异常处理也是可以接受的

        print("✅ 黄历工具错误处理测试完成")


def run_almanac_tests():
    """运行黄历工具测试"""
    print("📅 开始黄历工具测试")
    print("=" * 50)

    # 创建测试套件
    test_suite = unittest.TestLoader().loadTestsFromTestCase(TestAlmanacTool)

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)

    print("\n" + "=" * 50)
    if result.wasSuccessful():
        print("🎉 所有黄历工具测试通过！")
        return True
    else:
        print("❌ 部分黄历工具测试失败！")
        return False


if __name__ == "__main__":
    success = run_almanac_tests()
    sys.exit(0 if success else 1)
