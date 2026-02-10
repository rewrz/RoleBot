#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
缓存机制测试模块

测试动态对话引擎的缓存功能。
"""

import time
import logging
from dynamic_dialogue import create_engine

# 配置日志
logger = logging.getLogger(__name__)


def test_cache_functionality():
    """测试缓存基本功能"""
    print("🧪 测试缓存基本功能...")

    # 创建启用缓存的引擎
    engine = create_engine(enable_cache=True, cache_max_size=100, cache_ttl=3600)

    # 测试缓存统计
    stats = engine.get_cache_stats()
    print(f"初始缓存状态: {stats}")

    # 测试对话示例生成和缓存
    persona_name = "AyaseAmu"

    # 第一次请求（缓存未命中）
    start_time = time.time()
    result1 = engine.get_dialogue_examples(persona_name)
    first_request_time = time.time() - start_time

    print(f"第一次请求用时: {first_request_time:.3f}s")
    print(f"第一次结果长度: {len(result1)}")

    # 第二次请求（应该缓存命中）
    start_time = time.time()
    result2 = engine.get_dialogue_examples(persona_name)
    second_request_time = time.time() - start_time

    print(f"第二次请求用时: {second_request_time:.3f}s")
    print(f"第二次结果长度: {len(result2)}")

    # 验证结果一致性
    assert result1 == result2, "缓存结果应该一致"

    # 获取缓存统计
    stats = engine.get_cache_stats()
    print(f"缓存统计: {stats}")

    # 验证缓存命中
    assert stats['engine_stats']['cache_hits'] > 0, "应该有缓存命中"
    print("✅ 缓存命中测试通过")

    # 测试缓存清理
    engine.clear_cache()
    stats_after_clear = engine.get_cache_stats()
    print(f"清理后缓存状态: {stats_after_clear}")

    print("✅ 缓存基本功能测试完成")


def test_cache_performance():
    """测试缓存性能提升"""
    print("\n🚀 测试缓存性能提升...")

    # 测试无缓存性能
    engine_no_cache = create_engine(enable_cache=False)
    start_time = time.time()
    for i in range(5):
        engine_no_cache.get_dialogue_examples("AyaseAmu")
    no_cache_time = time.time() - start_time

    # 测试有缓存性能
    engine_with_cache = create_engine(enable_cache=True, cache_max_size=100, cache_ttl=3600)

    # 预热缓存
    engine_with_cache.get_dialogue_examples("AyaseAmu")

    start_time = time.time()
    for i in range(5):
        engine_with_cache.get_dialogue_examples("AyaseAmu")
    cache_time = time.time() - start_time

    print(f"无缓存耗时: {no_cache_time:.3f}s")
    print(f"有缓存耗时: {cache_time:.3f}s")

    if no_cache_time > 0:
        performance_improvement = ((no_cache_time - cache_time) / no_cache_time * 100)
        print(f"性能提升: {performance_improvement:.1f}%")
    else:
        print("处理时间过快，性能提升计算跳过")

    # 获取性能报告
    report = engine_with_cache.get_performance_report()
    print(f"\n性能报告:\n{report}")

    print("✅ 缓存性能测试完成")


def test_cache_preload():
    """测试缓存预热功能"""
    print("\n🔥 测试缓存预热功能...")

    engine = create_engine(enable_cache=True, cache_max_size=100, cache_ttl=3600)

    # 预热特定角色
    engine.preload_cache(["AyaseAmu", "AIgirl"])

    # 检查预热结果
    stats = engine.get_cache_stats()
    print(f"预热后缓存状态: {stats}")

    # 验证预热效果
    start_time = time.time()
    result = engine.get_dialogue_examples("AyaseAmu")
    cache_time = time.time() - start_time

    print(f"预热后请求用时: {cache_time:.3f}s")
    print(f"预热后结果长度: {len(result)}")

    print("✅ 缓存预热测试完成")


def main():
    """主测试函数"""
    print("=== 动态对话引擎缓存机制测试 ===\n")

    try:
        test_cache_functionality()
        test_cache_performance()
        test_cache_preload()

        print("\n🎉 所有缓存测试通过！")

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        raise


if __name__ == "__main__":
    main()
