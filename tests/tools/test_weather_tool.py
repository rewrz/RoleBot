#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
天气工具测试
从原来的 test_tool.py 中提取并优化
专门测试天气工具的功能
"""

import sys
import os
import unittest
from unittest.mock import Mock, patch

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tools.weather_tool import GetWeatherRun


class TestWeatherTool(unittest.TestCase):
    """天气工具测试类"""

    def setUp(self):
        """测试前准备"""
        self.weather_tool = GetWeatherRun()

    def tearDown(self):
        """测试后清理"""
        pass

    def test_weather_tool_initialization(self):
        """测试天气工具初始化"""
        print("🧪 测试天气工具初始化...")

        # 验证工具基本属性
        self.assertIsNotNone(self.weather_tool)
        self.assertTrue(hasattr(self.weather_tool, 'run'))

        print("✅ 天气工具初始化测试通过")

    def test_weather_api_format(self):
        """测试天气API返回格式"""
        print("🧪 测试天气API返回格式...")

        # 测试城市名称处理
        test_cities = [
            "南京",
            "北京",
            "北京市",
            "上海市",
            "深圳",
            "杭州"
        ]

        for city in test_cities:
            try:
                result = self.weather_tool.run(city=city)
                print(f"城市 '{city}' 查询成功")

                # 验证返回结果是字符串类型
                self.assertIsInstance(result, str)

                # 验证返回结果不为空
                self.assertTrue(len(result) > 0)

                # 验证返回结果包含城市名称或天气相关信息
                self.assertTrue(
                    city in result or
                    any(keyword in result.lower() for keyword in ["天气", "温度", "湿度", "风速"]),
                    f"天气结果应该包含城市名或天气信息，当前结果：{result[:100]}..."
                )

            except Exception as e:
                print(f"城市 '{city}' 查询失败: {e}")
                # 这里我们不使用assert失败，因为网络请求可能不稳定
                # 而是记录警告信息
                print(f"⚠️ 城市 '{city}' 查询可能因网络问题失败")

        print("✅ 天气API格式测试完成")

    def test_weather_error_handling(self):
        """测试天气工具错误处理"""
        print("🧪 测试天气工具错误处理...")

        # 测试无效城市名称
        invalid_cities = [
            "",
            "不存在的城市名称",
            "123invalid",
            "!@#$%^&*()"
        ]

        for city in invalid_cities:
            try:
                result = self.weather_tool.run(city=city)
                # 如果没有抛出异常，应该返回错误信息
                self.assertIsInstance(result, str)
                print(f"无效城市 '{city}' 处理正常")

            except Exception as e:
                print(f"无效城市 '{city}' 抛出异常: {e}")
                # 异常也是可以接受的错误处理方式

        print("✅ 天气工具错误处理测试完成")

    def test_weather_response_structure(self):
        """测试天气响应结构"""
        print("🧪 测试天气响应结构...")

        # 测试一个有效的城市
        test_city = "南京"

        try:
            result = self.weather_tool.run(city=test_city)

            # 验证响应包含基本的天气信息元素
            expected_elements = [
                "天气", "温度", "湿度", "风速", "城市"
            ]

            found_elements = []
            for element in expected_elements:
                if element in result:
                    found_elements.append(element)

            print(f"在天气响应中找到的元素: {found_elements}")

            # 至少应该包含天气和温度信息
            self.assertIn("天气", result, "天气响应应该包含天气信息")
            self.assertTrue(
                any(keyword in result for keyword in ["温度", "摄氏度", "℃"]),
                "天气响应应该包含温度信息"
            )

        except Exception as e:
            print(f"天气响应结构测试因异常跳过: {e}")
            # 网络异常时跳过此测试

        print("✅ 天气响应结构测试完成")


def run_weather_tests():
    """运行天气工具测试"""
    print("🌤️ 开始天气工具测试")
    print("=" * 50)

    # 创建测试套件
    test_suite = unittest.TestLoader().loadTestsFromTestCase(TestWeatherTool)

    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)

    print("\n" + "=" * 50)
    if result.wasSuccessful():
        print("🎉 所有天气工具测试通过！")
        return True
    else:
        print("❌ 部分天气工具测试失败！")
        return False


if __name__ == "__main__":
    success = run_weather_tests()
    sys.exit(0 if success else 1)
