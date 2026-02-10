#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
动态对话系统模块

提供可扩展的、兼容性优先的动态对话功能，支持：
- 传统角色（无属性）的完全兼容
- 简单属性角色的动态对话增强
- 复杂属性角色的三维矩阵对话
- 未来游戏化角色的完整支持

使用示例：
    from dynamic_dialogue import create_engine
    
    engine = create_engine()
    enhanced_prompt = engine.inject_dialogue_to_prompt(base_prompt, persona_name)
"""

from .core.engine import DynamicDialogueEngine

__version__ = "1.0.0"
__author__ = "XMPP_AI_GirlFriend Team"

def create_engine(enable_cache: bool = True, cache_max_size: int = 1000, cache_ttl: int = 3600,
                  enable_error_handling: bool = True):
    """
    创建动态对话引擎实例

    Args:
        enable_cache: 是否启用缓存
        cache_max_size: 缓存最大条目数
        cache_ttl: 缓存过期时间（秒）
        enable_error_handling: 是否启用错误处理

    Returns:
        DynamicDialogueEngine: 动态对话引擎实例
    """
    return DynamicDialogueEngine(
        enable_cache=enable_cache,
        cache_max_size=cache_max_size,
        cache_ttl=cache_ttl,
        enable_error_handling=enable_error_handling
    )

def get_dialogue_examples(persona_name: str, attributes: dict = None) -> str:
    """
    获取指定角色的对话示例（便捷函数）
    
    Args:
        persona_name: 角色名称
        attributes: 角色属性字典（可选）
        
    Returns:
        str: 格式化的对话示例文本
    """
    engine = create_engine()
    return engine.get_dialogue_examples(persona_name, attributes or {})

def inject_dialogue_to_prompt(base_prompt: str, persona_name: str, attributes: dict = None) -> str:
    """
    将动态对话示例注入到基础提示词中（便捷函数）
    
    Args:
        base_prompt: 基础提示词
        persona_name: 角色名称
        attributes: 角色属性字典（可选）
        
    Returns:
        str: 增强后的提示词
    """
    engine = create_engine()
    return engine.inject_dialogue_to_prompt(base_prompt, persona_name, attributes)

__all__ = [
    'DynamicDialogueEngine',
    'create_engine',
    'get_dialogue_examples',
    'inject_dialogue_to_prompt'
]
