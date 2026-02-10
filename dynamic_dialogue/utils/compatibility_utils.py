#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
兼容性工具模块

包含兼容性检测、配置迁移等功能。
"""

import logging
from typing import Dict, Any, List


class CompatibilityDetector:
    """
    兼容性检测器
    
    负责检测角色配置的兼容性级别。
    """
    
    def __init__(self):
        """初始化兼容性检测器"""
        self.logger = logging.getLogger(__name__)
    
    def detect_compatibility_level(self, persona_config: Dict[str, Any]) -> str:
        """
        检测角色配置的兼容性级别
        
        Args:
            persona_config: 角色配置字典
            
        Returns:
            str: 兼容性级别
                - 'legacy': 无属性配置，传统模式
                - 'simple': 有基础属性配置，简单模式
                - 'advanced': 有对话矩阵配置，高级模式
                - 'game': 有完整游戏化配置，游戏模式
        """
        try:
            # 检查是否有动态属性配置
            if "dynamic_attributes" not in persona_config:
                return "legacy"
            
            # 检查是否有对话矩阵配置
            if "dialogue_matrix" not in persona_config:
                return "simple"
            
            # 检查是否有状态矩阵配置（游戏化功能）
            if "state_matrix" in persona_config:
                return "game"
            
            # 有对话矩阵但无状态矩阵，为高级模式
            return "advanced"
            
        except Exception as e:
            self.logger.error(f"检测兼容性级别失败: {e}")
            return "legacy"
    
    def validate_legacy_config(self, persona_config: Dict[str, Any]) -> bool:
        """
        验证传统模式配置
        
        Args:
            persona_config: 角色配置
            
        Returns:
            bool: 是否有效
        """
        # 传统模式只需要有基本的prompt即可
        return "prompt" in persona_config
    
    def validate_simple_config(self, persona_config: Dict[str, Any]) -> bool:
        """
        验证简单模式配置
        
        Args:
            persona_config: 角色配置
            
        Returns:
            bool: 是否有效
        """
        if not self.validate_legacy_config(persona_config):
            return False
        
        # 简单模式需要有动态属性配置
        if "dynamic_attributes" not in persona_config:
            return False
        
        dynamic_attributes = persona_config["dynamic_attributes"]
        if not isinstance(dynamic_attributes, dict):
            return False
        
        # 验证每个属性配置
        for attr_name, attr_config in dynamic_attributes.items():
            if not isinstance(attr_config, dict):
                return False
            
            required_fields = ["description", "initial_value"]
            for field in required_fields:
                if field not in attr_config:
                    return False
        
        return True
    
    def validate_advanced_config(self, persona_config: Dict[str, Any]) -> bool:
        """
        验证高级模式配置
        
        Args:
            persona_config: 角色配置
            
        Returns:
            bool: 是否有效
        """
        if not self.validate_simple_config(persona_config):
            return False
        
        # 高级模式需要有对话矩阵配置
        if "dialogue_matrix" not in persona_config:
            return False
        
        dialogue_matrix = persona_config["dialogue_matrix"]
        if not isinstance(dialogue_matrix, dict):
            return False
        
        # 验证每个状态配置
        for state_key, state_data in dialogue_matrix.items():
            if not isinstance(state_data, dict):
                return False
            
            required_fields = ["description", "examples"]
            for field in required_fields:
                if field not in state_data:
                    return False
            
            # 验证示例格式
            examples = state_data["examples"]
            if not isinstance(examples, list):
                return False
            
            for example in examples:
                if not isinstance(example, dict):
                    return False
                
                if "user" not in example or "assistant" not in example:
                    return False
        
        return True
    
    def validate_game_config(self, persona_config: Dict[str, Any]) -> bool:
        """
        验证游戏模式配置
        
        Args:
            persona_config: 角色配置
            
        Returns:
            bool: 是否有效
        """
        if not self.validate_advanced_config(persona_config):
            return False
        
        # 游戏模式需要有状态矩阵配置
        if "state_matrix" not in persona_config:
            return False
        
        # 这里可以添加更多游戏化配置的验证逻辑
        # 目前先简单验证存在性
        return True


class ConfigMigrator:
    """
    配置迁移器
    
    负责将旧版本配置迁移到新版本。
    """
    
    def __init__(self):
        """初始化配置迁移器"""
        self.logger = logging.getLogger(__name__)
    
    def migrate_to_simple(self, persona_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        将传统配置迁移到简单模式
        
        Args:
            persona_config: 传统配置
            
        Returns:
            Dict[str, Any]: 迁移后的配置
        """
        try:
            migrated_config = persona_config.copy()
            
            # 如果没有动态属性，添加默认的好感度属性
            if "dynamic_attributes" not in migrated_config:
                migrated_config["dynamic_attributes"] = {
                    "好感度": {
                        "description": "表示对用户的亲近和喜欢程度，范围0-100。",
                        "initial_value": 50,
                        "update_rules": "根据对话内容动态调整。"
                    }
                }
            
            self.logger.info("配置已迁移到简单模式")
            return migrated_config
            
        except Exception as e:
            self.logger.error(f"迁移到简单模式失败: {e}")
            return persona_config
    
    def migrate_to_advanced(self, persona_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        将简单配置迁移到高级模式
        
        Args:
            persona_config: 简单配置
            
        Returns:
            Dict[str, Any]: 迁移后的配置
        """
        try:
            migrated_config = self.migrate_to_simple(persona_config)
            
            # 如果没有对话矩阵，添加基础的对话矩阵
            if "dialogue_matrix" not in migrated_config:
                migrated_config["dialogue_matrix"] = self._create_basic_dialogue_matrix()
            
            self.logger.info("配置已迁移到高级模式")
            return migrated_config
            
        except Exception as e:
            self.logger.error(f"迁移到高级模式失败: {e}")
            return persona_config
    
    def _create_basic_dialogue_matrix(self) -> Dict[str, Any]:
        """
        创建基础的对话矩阵
        
        Returns:
            Dict[str, Any]: 基础对话矩阵
        """
        return {
            "低好感度": {
                "description": "好感度较低时的对话风格",
                "examples": [
                    {
                        "user": "你好",
                        "assistant": "你好，有什么事吗？"
                    }
                ]
            },
            "高好感度": {
                "description": "好感度较高时的对话风格",
                "examples": [
                    {
                        "user": "你好",
                        "assistant": "你好呀！很高兴见到你！"
                    }
                ]
            }
        }
    
    def auto_migrate(self, persona_config: Dict[str, Any], target_level: str) -> Dict[str, Any]:
        """
        自动迁移配置到目标级别
        
        Args:
            persona_config: 原始配置
            target_level: 目标级别 ('simple', 'advanced', 'game')
            
        Returns:
            Dict[str, Any]: 迁移后的配置
        """
        try:
            detector = CompatibilityDetector()
            current_level = detector.detect_compatibility_level(persona_config)
            
            if current_level == target_level:
                return persona_config
            
            # 按级别顺序迁移
            migration_path = {
                'legacy': [],
                'simple': ['migrate_to_simple'],
                'advanced': ['migrate_to_simple', 'migrate_to_advanced'],
                'game': ['migrate_to_simple', 'migrate_to_advanced']  # 游戏模式暂不自动迁移
            }
            
            if target_level not in migration_path:
                self.logger.error(f"不支持的目标级别: {target_level}")
                return persona_config
            
            migrated_config = persona_config.copy()
            
            for migration_method in migration_path[target_level]:
                if hasattr(self, migration_method):
                    migrated_config = getattr(self, migration_method)(migrated_config)
            
            return migrated_config
            
        except Exception as e:
            self.logger.error(f"自动迁移失败: {e}")
            return persona_config
