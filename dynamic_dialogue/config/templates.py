#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
配置模板模块

提供不同复杂度级别的默认配置模板。
"""

from typing import Dict, Any


def get_legacy_template() -> Dict[str, Any]:
    """
    获取传统模式配置模板
    
    Returns:
        Dict[str, Any]: 传统模式配置模板
    """
    return {
        "prompt": "你是一个AI助手。",
        "metadata": {
            "assistant_name": "助手",
            "user_name": "用户",
            "user_nickname": "用户"
        }
    }


def get_simple_template() -> Dict[str, Any]:
    """
    获取简单模式配置模板
    
    Returns:
        Dict[str, Any]: 简单模式配置模板
    """
    return {
        "prompt": "你是一个有情感的AI助手。",
        "metadata": {
            "assistant_name": "助手",
            "user_name": "主人",
            "user_nickname": "主人"
        },
        "dynamic_attributes": {
            "好感度": {
                "description": "表示对用户的亲近和喜欢程度，范围0-100。",
                "initial_value": 50,
                "update_rules": "根据对话内容动态调整。"
            }
        }
    }


def get_advanced_template() -> Dict[str, Any]:
    """
    获取高级模式配置模板（三维矩阵）
    
    Returns:
        Dict[str, Any]: 高级模式配置模板
    """
    return {
        "prompt": "你是一个有丰富情感的AI角色。",
        "metadata": {
            "assistant_name": "角色",
            "user_name": "主人",
            "user_nickname": "主人"
        },
        "dynamic_attributes": {
            "好感度": {
                "description": "表示对主人的亲近和喜欢程度，范围0-100。",
                "initial_value": 55,
                "update_rules": "根据对话内容动态调整。"
            },
            "欲望度": {
                "description": "表示当前对亲密互动的渴望程度，范围0-100。",
                "initial_value": 30,
                "update_rules": "根据对话氛围动态调整。"
            },
            "快感度": {
                "description": "表示在亲密互动中的愉悦程度，范围0-100。",
                "initial_value": 0,
                "update_rules": "仅在亲密互动时变化。"
            }
        },
        "dialogue_matrix": {
            "低好感度_低欲望度_低快感度": {
                "description": "冷淡疏远状态",
                "examples": [
                    {
                        "user": "你好",
                        "assistant": "你好，有什么事吗？"
                    }
                ]
            },
            "高好感度_高欲望度_高快感度": {
                "description": "完全沉浸状态",
                "examples": [
                    {
                        "user": "感觉怎么样？",
                        "assistant": "好舒服……主人……人家要升级了……"
                    }
                ]
            }
        }
    }


def get_game_template() -> Dict[str, Any]:
    """
    获取游戏化模式配置模板（预留）
    
    Returns:
        Dict[str, Any]: 游戏化模式配置模板
    """
    return {
        "prompt": "你是一个游戏化AI角色。",
        "metadata": {
            "assistant_name": "游戏角色",
            "user_name": "玩家",
            "user_nickname": "玩家"
        },
        "dynamic_attributes": {
            "好感度": {
                "description": "表示对玩家的好感度，范围0-100。",
                "initial_value": 50,
                "update_rules": "根据游戏互动动态调整。"
            },
            "等级": {
                "description": "角色等级，范围1-100。",
                "initial_value": 1,
                "update_rules": "根据互动频率和质量提升。"
            }
        },
        "state_matrix": {
            # 游戏化状态矩阵配置（预留）
        }
    }


def get_template_by_level(level: str) -> Dict[str, Any]:
    """
    根据级别获取配置模板
    
    Args:
        level: 兼容性级别 ('legacy', 'simple', 'advanced', 'game')
        
    Returns:
        Dict[str, Any]: 对应的配置模板
    """
    templates = {
        'legacy': get_legacy_template,
        'simple': get_simple_template,
        'advanced': get_advanced_template,
        'game': get_game_template
    }
    
    if level in templates:
        return templates[level]()
    else:
        return get_legacy_template()


def validate_template(template: Dict[str, Any], level: str) -> bool:
    """
    验证配置模板的有效性
    
    Args:
        template: 配置模板
        level: 目标级别
        
    Returns:
        bool: 是否有效
    """
    try:
        # 基本验证：必须有prompt
        if "prompt" not in template:
            return False
        
        if level in ['simple', 'advanced', 'game']:
            if "dynamic_attributes" not in template:
                return False
        
        if level in ['advanced', 'game']:
            if "dialogue_matrix" not in template:
                return False
        
        if level == 'game':
            if "state_matrix" not in template:
                return False
        
        return True
        
    except Exception:
        return False
