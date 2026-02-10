#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dify工作流集成使用示例
演示如何使用XMPP机器人调用Dify工作流
"""

import asyncio
import logging
from unittest.mock import Mock

# 设置日志级别
logging.basicConfig(level=logging.INFO, format='%(levelname)-8s %(message)s')

def demonstrate_dify_usage():
    """
    演示Dify工作流的使用方法
    """
    print("🚀 Dify工作流集成使用演示")
    print("=" * 50)

    # 模拟用户与机器人的对话
    conversations = [
        {
            "user": "你好",
            "expected_response": "问候回复"
        },
        {
            "user": "/help",
            "expected_response": "显示帮助信息，包含/dify指令"
        },
        {
            "user": "/dify list",
            "expected_response": "列出所有可用工作流"
        },
        {
            "user": "/dify 每日热点",
            "expected_response": "立即确认并在后台执行"
        },
        {
            "user": "/dify 每日热点 result_num=10",
            "expected_response": "带参数的工作流执行"
        },
        {
            "user": "/status",
            "expected_response": "显示机器人状态"
        },
        {
            "user": "/reset",
            "expected_response": "重置会话"
        }
    ]

    print("\n📋 模拟对话流程：")
    print("-" * 30)

    for i, conv in enumerate(conversations, 1):
        print(f"{i}. 用户：{conv['user']}")
        print(f"   预期：{conv['expected_response']}")
        print()

    print("\n💡 实际使用说明：")
    print("-" * 30)
    print("1. 启动机器人：python xmpp_bot.py")
    print("2. 使用XMPP客户端连接到机器人")
    print("3. 发送上述指令进行测试")
    print("4. 观察后台工作流的异步执行")

    print("\n🔧 扩展新工作流：")
    print("-" * 30)
    print("1. 编辑 config.py 文件")
    print("2. 在 DIFY_WORKFLOWS 中添加新配置")
    print("3. 重启机器人")
    print("4. 使用 /dify list 验证")
    print("5. 开始使用新工作流")

    print("\n📊 系统特性：")
    print("-" * 30)
    print("✅ 多API支持 - 可同时配置多个OpenAI API，自动切换防失效")
    print("✅ 多工作流支持 - 可同时配置多个Dify工作流")
    print("✅ 异步执行 - 长时间任务不阻塞响应")
    print("✅ 参数覆盖 - 运行时动态修改参数")
    print("✅ 错误处理 - 完善的错误处理机制")
    print("✅ 日志记录 - 详细的操作日志")
    print("✅ 灵活配置 - 无需修改代码即可添加工作流")
    print("✅ 每日黄历 - 每日定时播报黄历信息")
    print("✅ 记忆总结 - 智能对话记忆管理和自动总结")
    print("✅ 健康监控 - 实时系统状态监控和自动维护")
    print("✅ 多角色卡支持 - 支持多个AI角色卡，节日祝福自动适配角色性格")
    print("✅ 节日提醒系统 - 支持27种节日和节气，基于角色卡动态生成祝福")
    print("✅ 临时提醒功能 - 支持工作、私人、紧急等多种提醒类型")
    print("✅ 智能节日调度 - 自动检测并合并同时间段的节日事件")

    print("\n🎯 适用场景：")
    print("-" * 30)
    print("• 新闻热点抓取和摘要")
    print("• 文档翻译和处理")
    print("• 数据分析和报告生成")
    print("• 内容创作和编辑")
    print("• 定时任务和提醒")
    print("• 批量数据处理")

    print("\n" + "=" * 50)
    print("🎉 Dify工作流集成系统演示完成！")
    print("现在您可以开始使用这个强大的工作流系统了！")


def demonstrate_holiday_features():
    """
    演示节日功能的多角色卡支持
    """
    print("\n🗓️ 节日功能演示 - 多角色卡支持")
    print("=" * 50)

    print("\n📅 节日功能特性：")
    print("-" * 30)
    print("✅ 支持27种节日和节气")
    print("✅ 基于角色卡动态生成祝福")
    print("✅ 自动适配不同角色性格")
    print("✅ 智能节日事件调度")
    print("✅ 临时提醒功能")

    print("\n🎭 角色卡适配示例：")
    print("-" * 30)

    # 模拟不同角色的节日祝福
    holiday_scenarios = [
        {
            "holiday": "春节",
            "persona": "牧濑红莉栖",
            "greeting_style": "科学+傲娇+关心",
            "example": "结合节日传统习俗，但要融入科学观察和不坦率的关心"
        },
        {
            "holiday": "情人节",
            "persona": "加藤惠",
            "greeting_style": "平静+可靠+温柔",
            "example": "用平静的方式表达温柔的关心，体现可靠的伙伴关系"
        },
        {
            "holiday": "冬至",
            "persona": "牧濑红莉栖",
            "greeting_style": "科学分析+体贴提醒",
            "example": "从热力学定律角度分析保暖重要性，但表达关心之情"
        }
    ]

    for scenario in holiday_scenarios:
        print(f"\n🎪 节日：{scenario['holiday']}")
        print(f"👤 角色：{scenario['persona']}")
        print(f"🎨 风格：{scenario['greeting_style']}")
        print(f"💡 示例：{scenario['example']}")

    print("\n⏰ 节日配置示例：")
    print("-" * 30)
    print("# 在 config.py 中配置节日：")
    print("CUSTOM_HOLIDAYS = [")
    print("    {")
    print("        'name': '我的生日',")
    print("        'type': 'lunar',")
    print("        'month': 1, 'day': 1,")
    print("        'greeting_template': 'personal',  # 使用个人模板")
    print("        'reminder_template': 'personal',  # 使用个人模板")
    print("        'greeting_time': '08:00',")
    print("        'reminder_time': '20:00',")
    print("        'remind_days': [7, 3, 1]")
    print("    }")
    print("]")

    print("\n📋 节日指令：")
    print("-" * 30)
    print("• /remind <时间描述> <提醒内容> - 设置临时提醒")
    print("• 系统自动发送节日祝福和提醒")
    print("• 支持工作提醒、私人提醒、紧急提醒等多种类型")

    print("\n🎁 节日祝福自动发送：")
    print("-" * 30)
    print("• 传统节日：春节、中秋、端午、元宵、清明、重阳")
    print("• 现代节日：圣诞、情人节、万圣节、感恩节")
    print("• 文化节日：国庆、元旦、劳动节、儿童节、教师节")
    print("• 二十四节气：冬至、夏至、春分、秋分、立春等")
    print("• 个人节日：生日、恋爱纪念日、母亲节、父亲节")

    print("\n" + "=" * 50)
    print("🎊 节日功能演示完成！")
    print("节日祝福现在完全基于角色卡配置，更加个性化和丰富！")

if __name__ == "__main__":
    demonstrate_dify_usage()
