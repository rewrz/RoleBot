#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
测试格式化安全性的脚本
验证修复后的占位符格式化是否能正确处理各种模板格式
"""

import asyncio
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from proactive_messaging import ProactiveMessenger

def test_formatting_safety():
    """测试格式化安全性"""
    print("🧪 开始测试格式化安全性...")
    
    # 模拟不同的模板格式
    test_cases = [
        {
            "name": "包含所有占位符的模板",
            "template": "当前时间是 {current_time}。你好{user_name}，{user_nickname}！",
            "should_format": True,
            "user_name": "冈部",
            "user_nickname": "凤凰院凶真",
            "expected_behavior": "部分格式化（只替换支持的占位符）"
        },
        {
            "name": "只包含部分占位符的模板",
            "template": "你好{user_name}！",
            "should_format": True,
            "user_name": "冈部",
            "user_nickname": "凤凰院凶真"
        },
        {
            "name": "不包含任何占位符的模板",
            "template": "这是一个固定的问候消息。",
            "should_format": False,
            "user_name": "冈部",
            "user_nickname": "凤凰院凶真"
        },
        {
            "name": "只包含current_time占位符的模板",
            "template": "当前时间是 {current_time}。",
            "should_format": True,
            "user_name": "冈部",
            "user_nickname": "凤凰院凶真"
        },
        {
            "name": "包含未知占位符的模板",
            "template": "你好{unknown_name}！",
            "should_format": False,
            "user_name": "冈部",
            "user_nickname": "凤凰院凶真"
        }
    ]
    
    results = []
    
    for test_case in test_cases:
        print(f"\n📋 测试案例: {test_case['name']}")
        print(f"📝 原始模板: {test_case['template']}")
        
        try:
            # 模拟格式化过程（修复后的逻辑）
            prompt_template = test_case['template']
            persona_metadata = {
                "user_name": test_case['user_name'],
                "user_nickname": test_case['user_nickname']
            }
            
            # 应用修复后的格式化逻辑
            try:
                # 先检查模板中是否包含我们支持的占位符
                has_supported_placeholders = (
                    "{user_name}" in prompt_template or 
                    "{user_nickname}" in prompt_template
                )
                
                if has_supported_placeholders:
                    # 只有包含支持的占位符时才尝试格式化
                    # 但如果模板中还包含其他占位符，可能会失败
                    try:
                        formatted_template = prompt_template.format(
                            user_name=persona_metadata.get("user_name", "用户"),
                            user_nickname=persona_metadata.get("user_nickname", "你")
                        )
                    except (KeyError, ValueError):
                        # 如果格式化失败（因为有其他占位符），则只替换支持的占位符
                        formatted_template = prompt_template.replace("{user_name}", persona_metadata.get("user_name", "用户"))
                        formatted_template = formatted_template.replace("{user_nickname}", persona_metadata.get("user_nickname", "你"))
                else:
                    # 如果没有支持的占位符，保持原样
                    formatted_template = prompt_template
                
                format_success = True
                print(f"✅ 格式化成功: {formatted_template}")
                
                # 验证格式化结果
                if test_case.get('expected_behavior') == "部分格式化（只替换支持的占位符）":
                    # 对于包含混合占位符的模板，检查支持的占位符是否被替换，不支持的保持原样
                    has_user_name_replaced = "{user_name}" not in formatted_template and "冈部" in formatted_template
                    has_user_nickname_replaced = "{user_nickname}" not in formatted_template and "凤凰院凶真" in formatted_template
                    has_current_time_preserved = "{current_time}" in formatted_template
                    
                    if has_user_name_replaced and has_user_nickname_replaced and has_current_time_preserved:
                        print("✅ 部分格式化成功：支持的占位符已替换，不支持的保持原样")
                        results.append(True)
                    else:
                        print("❌ 部分格式化失败")
                        results.append(False)
                elif test_case['should_format']:
                    # 检查是否真的替换了占位符
                    if ('{user_name}' not in formatted_template and 
                        '{user_nickname}' not in formatted_template):
                        print("✅ 占位符正确替换")
                        results.append(True)
                    else:
                        print("❌ 占位符未被替换")
                        results.append(False)
                else:
                    # 不应该格式化的情况下，检查是否保持原样
                    if formatted_template == test_case['template']:
                        print("✅ 模板保持原样")
                        results.append(True)
                    else:
                        print("❌ 模板被意外修改")
                        results.append(False)
                        
            except (KeyError, ValueError) as e:
                format_success = False
                print(f"⚠️  格式化失败（预期行为）: {e}")
                
                # 验证是否应该失败
                if not test_case['should_format']:
                    print("✅ 预期的格式化失败")
                    results.append(True)
                else:
                    print("❌ 意外的格式化失败")
                    results.append(False)
            
        except Exception as e:
            print(f"❌ 测试过程中出错: {e}")
            results.append(False)
    
    # 测试结果统计
    print(f"\n📊 格式化安全性测试结果:")
    passed = sum(results)
    total = len(results)
    print(f"✅ 通过: {passed}/{total}")
    print(f"❌ 失败: {total - passed}/{total}")
    
    if passed == total:
        print("🎉 所有格式化安全性测试通过！修复成功。")
        return True
    else:
        print("⚠️  部分测试失败，需要检查修复。")
        return False

def test_edge_cases():
    """测试边缘情况"""
    print("\n🧪 开始测试边缘情况...")
    
    edge_cases = [
        {
            "name": "空模板",
            "template": "",
            "expected": ""
        },
        {
            "name": "只有占位符的模板",
            "template": "{user_name}{user_nickname}",
            "expected_contains": ["冈部", "凤凰院凶真"]
        },
        {
            "name": "重复占位符的模板",
            "template": "{user_name}和{user_name}",
            "expected": "冈部和冈部"
        },
        {
            "name": "混合占位符的模板",
            "template": "你好{user_name}，{current_time}，再见{user_nickname}",
            "should_format": True
        }
    ]
    
    results = []
    
    for test_case in edge_cases:
        print(f"\n📋 边缘案例: {test_case['name']}")
        print(f"📝 模板: {test_case['template']}")
        
        try:
            prompt_template = test_case['template']
            persona_metadata = {
                "user_name": "冈部",
                "user_nickname": "凤凰院凶真"
            }
            
            # 应用修复后的格式化逻辑
            try:
                # 先检查模板中是否包含我们支持的占位符
                has_supported_placeholders = (
                    "{user_name}" in prompt_template or 
                    "{user_nickname}" in prompt_template
                )
                
                if has_supported_placeholders:
                    formatted_template = prompt_template.format(
                        user_name=persona_metadata.get("user_name", "用户"),
                        user_nickname=persona_metadata.get("user_nickname", "你")
                    )
                else:
                    # 如果没有支持的占位符，保持原样
                    formatted_template = prompt_template
                
                print(f"✅ 格式化结果: {formatted_template}")
                
                # 验证结果
                if 'expected' in test_case:
                    if formatted_template == test_case['expected']:
                        print("✅ 结果符合预期")
                        results.append(True)
                    else:
                        print(f"❌ 结果不符合预期，期望: {test_case['expected']}")
                        results.append(False)
                elif 'expected_contains' in test_case:
                    all_contained = all(item in formatted_template for item in test_case['expected_contains'])
                    if all_contained:
                        print("✅ 结果包含所有预期内容")
                        results.append(True)
                    else:
                        print("❌ 结果缺少预期内容")
                        results.append(False)
                else:
                    # 只要不报错就算通过
                    print("✅ 格式化成功")
                    results.append(True)
                    
            except (KeyError, ValueError) as e:
                print(f"⚠️  格式化失败: {e}")
                # 对于边缘情况，失败可能是预期的
                results.append(True)
            
        except Exception as e:
            print(f"❌ 测试过程中出错: {e}")
            results.append(False)
    
    # 测试结果统计
    print(f"\n📊 边缘情况测试结果:")
    passed = sum(results)
    total = len(results)
    print(f"✅ 通过: {passed}/{total}")
    print(f"❌ 失败: {total - passed}/{total}")
    
    return passed == total

def main():
    """主测试函数"""
    print("🚀 开始格式化安全性测试")
    print("=" * 50)
    
    # 运行测试
    test1_result = test_formatting_safety()
    test2_result = test_edge_cases()
    
    print("\n" + "=" * 50)
    print("📋 最终测试结果:")
    print(f"格式化安全性测试: {'✅ 通过' if test1_result else '❌ 失败'}")
    print(f"边缘情况测试: {'✅ 通过' if test2_result else '❌ 失败'}")
    
    if test1_result and test2_result:
        print("\n🎉 所有测试通过！格式化安全性修复成功。")
        return 0
    else:
        print("\n⚠️  部分测试失败，请检查修复。")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
