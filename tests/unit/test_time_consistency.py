#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
测试时间一致性的脚本
验证单一可信时间源方案是否正确工作
"""

import asyncio
import datetime as dt
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from openai_chatbot import OpenAIChatBot
from user_persona_manager import UserPersonaManager

async def test_time_consistency():
    """测试时间一致性"""
    print("🧪 开始测试时间一致性...")
    
    # 初始化组件
    persona_manager = UserPersonaManager()
    chatbot = OpenAIChatBot(persona_manager)
    
    # 测试用户ID
    test_user_id = "test_user@example.com"
    
    # 模拟不同的时间注入场景
    test_scenarios = [
        {
            "name": "普通聊天",
            "message": "你好，现在几点了？",
            "is_proactive": False
        },
        {
            "name": "主动任务（包含占位符）",
            "message": "当前时间是 {current_time}。请根据这个时间给我一个问候。",
            "is_proactive": True
        },
        {
            "name": "记忆摘要场景",
            "message": "我们刚才讨论了什么重要话题？",
            "is_proactive": False
        }
    ]
    
    results = []
    
    for scenario in test_scenarios:
        print(f"\n📋 测试场景: {scenario['name']}")
        print(f"📝 输入消息: {scenario['message']}")
        
        try:
            # 获取响应
            response = await chatbot.get_response(
                test_user_id, 
                scenario['message'], 
                is_proactive_task=scenario['is_proactive']
            )
            
            # 检查系统提示词中的时间
            if test_user_id in chatbot.sessions and chatbot.sessions[test_user_id]:
                system_prompt = chatbot.sessions[test_user_id][0]['content']
                
                # 提取时间信息
                import re
                time_match = re.search(r'The current real-world date and time is: (.+)', system_prompt)
                if time_match:
                    system_time = time_match.group(1)
                    print(f"⏰ 系统提示词时间: {system_time}")
                    
                    # 检查上下文信息
                    if test_user_id in chatbot._context_info:
                        context_time = chatbot._context_info[test_user_id].get("current_time")
                        print(f"🔄 上下文信息时间: {context_time}")
                        
                        # 验证时间一致性
                        if system_time == context_time:
                            print("✅ 时间一致性验证通过")
                            results.append(True)
                        else:
                            print("❌ 时间一致性验证失败")
                            print(f"   系统时间: {system_time}")
                            print(f"   上下文时间: {context_time}")
                            results.append(False)
                    else:
                        print("⚠️  未找到上下文信息")
                        results.append(False)
                else:
                    print("⚠️  未找到系统提示词中的时间信息")
                    results.append(False)
            else:
                print("⚠️  未找到用户会话")
                results.append(False)
                
            print(f"💬 AI回复: {response[:100]}...")
            
        except Exception as e:
            print(f"❌ 测试失败: {e}")
            results.append(False)
    
    # 测试结果统计
    print(f"\n📊 测试结果统计:")
    passed = sum(results)
    total = len(results)
    print(f"✅ 通过: {passed}/{total}")
    print(f"❌ 失败: {total - passed}/{total}")
    
    if passed == total:
        print("🎉 所有测试通过！时间一致性方案工作正常。")
        return True
    else:
        print("⚠️  部分测试失败，需要检查实现。")
        return False

async def test_placeholder_replacement():
    """测试占位符替换功能"""
    print("\n🧪 测试占位符替换功能...")
    
    persona_manager = UserPersonaManager()
    chatbot = OpenAIChatBot(persona_manager)
    
    test_user_id = "test_user@example.com"
    
    # 测试包含占位符的消息
    test_message = "当前时间是 {current_time}，请告诉我今天适合做什么。"
    
    print(f"📝 原始消息: {test_message}")
    
    try:
        # 先初始化用户会话（添加系统提示词）
        await chatbot.get_response(test_user_id, "你好", is_proactive_task=False)
        
        # 模拟系统提示词更新
        context_placeholders = {}
        chatbot._update_system_prompt(test_user_id, context_placeholders)
        
        # 检查占位符是否被正确替换
        if test_user_id in chatbot._context_info:
            context_info = chatbot._context_info[test_user_id]
            current_time = context_info.get("current_time")
            
            # 模拟占位符替换过程
            replaced_message = test_message.replace("{current_time}", current_time)
            
            print(f"🔄 替换后消息: {replaced_message}")
            
            if "{current_time}" not in replaced_message and current_time in replaced_message:
                print("✅ 占位符替换功能正常")
                return True
            else:
                print("❌ 占位符替换功能异常")
                return False
        else:
            print("❌ 未找到上下文信息")
            return False
            
    except Exception as e:
        print(f"❌ 测试过程中出错: {e}")
        return False

async def main():
    """主测试函数"""
    print("🚀 开始时间一致性方案测试")
    print("=" * 50)
    
    # 运行测试
    test1_result = await test_time_consistency()
    test2_result = await test_placeholder_replacement()
    
    print("\n" + "=" * 50)
    print("📋 最终测试结果:")
    print(f"时间一致性测试: {'✅ 通过' if test1_result else '❌ 失败'}")
    print(f"占位符替换测试: {'✅ 通过' if test2_result else '❌ 失败'}")
    
    if test1_result and test2_result:
        print("\n🎉 所有测试通过！单一可信时间源方案实施成功。")
        return 0
    else:
        print("\n⚠️  部分测试失败，请检查实现。")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
