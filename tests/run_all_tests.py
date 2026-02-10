#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
统一测试运行器
替代原来的 run_all_holiday_tests.py
运行所有分类后的测试套件
"""

import sys
import os
import unittest
import importlib.util
from pathlib import Path

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)


class TestSuiteRunner:
    """测试套件运行器"""

    def __init__(self):
        self.test_results = {}
        self.test_modules = {
            'unit': [
                'tests.unit.test_holiday_manager',
            ],
            'integration': [
                'tests.integration.test_holiday_integration',
            ],
            'functional': [
                'tests.functional.test_image_generation',
                'tests.functional.test_reasoning_management',
                'tests.functional.test_robustness',
            ],
            'tools': [
                'tests.tools.test_weather_tool',
                'tests.tools.test_almanac_tool',
            ]
        }

    def load_test_module(self, module_name):
        """动态加载测试模块"""
        try:
            # 处理相对模块名
            if module_name.startswith('tests.'):
                module_path = module_name.replace('.', os.sep) + '.py'
                full_path = os.path.join(project_root, module_path)

                if not os.path.exists(full_path):
                    print(f"⚠️ 测试模块不存在: {full_path}")
                    return None

                # 动态导入模块
                spec = importlib.util.spec_from_file_location(module_name, full_path)
                if spec is None or spec.loader is None:
                    print(f"⚠️ 无法加载测试模块: {module_name}")
                    return None

                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                return module
            else:
                # 尝试直接导入
                return __import__(module_name, fromlist=[''])

        except Exception as e:
            print(f"❌ 加载测试模块失败 {module_name}: {e}")
            return None

    def run_test_category(self, category_name, module_names):
        """运行指定类别的测试"""
        print(f"\n🧪 运行 {category_name} 测试")
        print("=" * 60)

        category_results = []
        total_tests = 0
        total_failures = 0

        for module_name in module_names:
            print(f"\n📂 加载模块: {module_name}")

            module = self.load_test_module(module_name)
            if module is None:
                continue

            try:
                # 查找测试类和函数
                test_classes = []
                test_functions = []

                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (isinstance(attr, type) and
                        issubclass(attr, unittest.TestCase) and
                        attr != unittest.TestCase):
                        test_classes.append(attr)
                    elif attr_name.startswith('test_') and callable(attr):
                        test_functions.append(attr_name)

                if test_classes:
                    # 运行测试类
                    for test_class in test_classes:
                        print(f"  运行测试类: {test_class.__name__}")
                        suite = unittest.TestLoader().loadTestsFromTestCase(test_class)
                        runner = unittest.TextTestRunner(verbosity=2)
                        result = runner.run(suite)

                        category_results.append({
                            'module': module_name,
                            'class': test_class.__name__,
                            'tests': result.testsRun,
                            'failures': len(result.failures),
                            'errors': len(result.errors)
                        })

                        total_tests += result.testsRun
                        total_failures += len(result.failures) + len(result.errors)

                elif hasattr(module, 'run_all_tests') and callable(getattr(module, 'run_all_tests')):
                    # 对于有独立运行函数的模块，直接调用
                    print(f"  运行独立测试函数")
                    try:
                        success = module.run_all_tests()
                        category_results.append({
                            'module': module_name,
                            'tests': 1,
                            'failures': 0 if success else 1,
                            'errors': 0
                        })
                        total_tests += 1
                        total_failures += 0 if success else 1
                    except Exception as e:
                        print(f"  ❌ 独立测试函数执行失败: {e}")
                        category_results.append({
                            'module': module_name,
                            'error': str(e)
                        })
                        total_failures += 1

                elif test_functions:
                    # 运行独立测试函数
                    print(f"  运行测试函数: {test_functions}")
                    suite = unittest.TestSuite()

                    for func_name in test_functions:
                        # 创建一个临时的测试类来包装函数
                        class TempTestCase(unittest.TestCase):
                            def run_test(self):
                                func = getattr(module, func_name)
                                func()

                        temp_test = TempTestCase(func_name)
                        suite.addTest(unittest.TestLoader().loadTestsFromTestCase(type(temp_test)))

                    runner = unittest.TextTestRunner(verbosity=2)
                    result = runner.run(suite)

                    category_results.append({
                        'module': module_name,
                        'functions': test_functions,
                        'tests': result.testsRun,
                        'failures': len(result.failures),
                        'errors': len(result.errors)
                    })

                    total_tests += result.testsRun
                    total_failures += len(result.failures) + len(result.errors)

                else:
                    print(f"  ⚠️ 模块 {module_name} 中未找到测试类或函数")

            except Exception as e:
                print(f"❌ 运行模块 {module_name} 时出错: {e}")
                category_results.append({
                    'module': module_name,
                    'error': str(e)
                })
                total_failures += 1

        # 保存分类结果
        self.test_results[category_name] = {
            'modules': category_results,
            'total_tests': total_tests,
            'total_failures': total_failures,
            'passed': total_failures == 0
        }

        return total_failures == 0

    def run_all_tests(self):
        """运行所有测试"""
        print("🚀 开始统一测试套件")
        print("=" * 80)

        all_passed = True

        for category, modules in self.test_modules.items():
            category_passed = self.run_test_category(category, modules)
            if not category_passed:
                all_passed = False

        return all_passed

    def print_summary(self):
        """打印测试总结"""
        print("\n" + "=" * 80)
        print("📊 统一测试结果总结")
        print("=" * 80)

        total_all_tests = 0
        total_all_failures = 0

        for category, results in self.test_results.items():
            print(f"\n📂 {category.upper()} 测试:")
            print("-" * 50)

            modules = results['modules']
            total_tests = results['total_tests']
            total_failures = results['total_failures']
            passed = results['passed']

            total_all_tests += total_tests
            total_all_failures += total_failures

            print(f"模块数: {len(modules)}")
            print(f"测试数: {total_tests}")
            print(f"失败数: {total_failures}")
            print(f"状态: {'✅ 通过' if passed else '❌ 失败'}")

            # 详细的模块结果
            for module_result in modules:
                if 'error' in module_result:
                    print(f"  ❌ {module_result['module']}: {module_result['error']}")
                else:
                    print(f"  ✅ {module_result['module']}: {module_result['tests']} 测试")

        print("\n" + "=" * 80)
        print(f"🎯 总体统计:{total_all_tests}")
        print(f"总失败数: {total_all_failures}")
        print(f"通过率: {(total_all_tests - total_all_failures) / total_all_tests * 100:.1f}%")
        if total_all_failures == 0:
            print("🎉 所有测试通过！项目测试状态良好。")
        else:
            print("❌ 部分测试失败，请检查相关功能。")

        return total_all_failures == 0


def main():
    """主函数"""
    runner = TestSuiteRunner()

    # 运行所有测试
    success = runner.run_all_tests()

    # 打印总结
    final_success = runner.print_summary()

    return final_success


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
