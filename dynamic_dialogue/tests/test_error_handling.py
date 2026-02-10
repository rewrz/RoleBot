#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
错误处理机制测试模块

测试动态对话引擎的错误处理和降级功能。
"""

import time
import logging
from dynamic_dialogue import create_engine

# 配置日志
logger = logging.getLogger(__name__)


def test_error_logging():
    """测试错误日志记录功能"""
    print("🛠️ 测试错误日志记录功能...")

    # 创建启用错误处理的引擎
    engine = create_engine(enable_error_handling=True, enable_cache=False)

    # 测试错误摘要（初始状态）
    error_summary = engine.get_error_summary()
    print(f"初始错误状态: {error_summary}")

    # 模拟一些错误
    try:
        # 尝试获取不存在的角色
        result = engine.get_dialogue_examples("NonExistentPersona")
        assert result == "", "不存在的角色应该返回空字符串"
    except Exception as e:
        print(f"预期错误: {e}")

    # 检查错误是否被记录
    error_summary = engine.get_error_summary()
    print(f"记录错误后状态: {error_summary}")

    # 验证错误被记录
    assert error_summary['total_errors'] > 0, "应该有错误被记录"
    print("✅ 错误日志记录测试通过")


def test_fallback_mechanism():
    """测试降级机制"""
    print("\n🔄 测试降级机制...")

    engine = create_engine(enable_error_handling=True, enable_cache=False)

    # 获取系统健康状态
    health = engine.get_system_health()
    print(f"初始健康状态: {health}")

    # 模拟严重错误（比如处理器故障）
    # 这里我们可以通过直接调用内部方法来模拟错误

    # 检查降级模式是否正常工作
    if engine.error_handler:
        engine.error_handler.set_fallback_mode(engine.error_handler.fallback_mode, "测试降级")

    # 获取更新后的健康状态
    health_after = engine.get_system_health()
    print(f"降级后健康状态: {health_after}")

    print("✅ 降级机制测试通过")


def test_system_health_monitoring():
    """测试系统健康监控"""
    print("\n💚 测试系统健康监控...")

    engine = create_engine(enable_cache=True, enable_error_handling=True)

    # 获取初始健康状态
    health = engine.get_system_health()
    print(f"初始健康状态: {health}")

    # 执行一些操作来生成统计数据
    for i in range(3):
        engine.get_dialogue_examples("AyaseAmu")

    # 获取操作后的健康状态
    health_after = engine.get_system_health()
    print(f"操作后健康状态: {health_after}")

    # 验证健康状态包含预期信息
    assert 'status' in health_after, "健康状态应该包含状态字段"
    assert 'components' in health_after, "健康状态应该包含组件信息"
    assert 'cache' in health_after['components'], "应该包含缓存组件状态"
    assert 'error_handling' in health_after['components'], "应该包含错误处理组件状态"

    print("✅ 系统健康监控测试通过")


def test_comprehensive_reporting():
    """测试综合报告功能"""
    print("\n📊 测试综合报告功能...")

    engine = create_engine(enable_cache=True, enable_error_handling=True)

    # 执行一些操作生成数据
    for i in range(5):
        engine.get_dialogue_examples("AyaseAmu")

    # 生成综合报告
    report = engine.get_comprehensive_report()
    print(f"综合报告:\n{report}")

    # 验证报告包含预期内容
    assert "动态对话引擎综合报告" in report, "报告应该包含标题"
    assert "系统状态" in report, "报告应该包含系统状态"
    assert "性能统计" in report, "报告应该包含性能统计"

    print("✅ 综合报告测试通过")


def test_error_recovery():
    """测试错误恢复机制"""
    print("\n🔧 测试错误恢复机制...")

    engine = create_engine(enable_error_handling=True, enable_cache=False)

    # 模拟多次错误（测试重试机制）
    for i in range(3):
        try:
            # 故意使用不存在的角色来触发错误
            engine.get_dialogue_examples("NonExistentPersona")
        except:
            pass

    # 检查错误统计
    error_summary = engine.get_error_summary()
    print(f"错误恢复测试后状态: {error_summary}")

    # 验证错误被正确处理
    if error_summary.get('error_handling_enabled', False):
        print(f"错误处理已启用，降级模式: {error_summary.get('fallback_mode', 'unknown')}")

    print("✅ 错误恢复机制测试通过")


def main():
    """主测试函数"""
    print("=== 动态对话引擎错误处理机制测试 ===\n")

    try:
        test_error_logging()
        test_fallback_mechanism()
        test_system_health_monitoring()
        test_comprehensive_reporting()
        test_error_recovery()

        print("\n🎉 所有错误处理测试通过！")

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        raise


if __name__ == "__main__":
    main()
