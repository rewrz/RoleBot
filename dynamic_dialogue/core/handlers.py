#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
对话处理器模块

包含不同兼容性级别的处理器实现。
"""

import logging
import random
from typing import Dict, Any, List, Optional
from abc import ABC, abstractmethod
from ..utils.dialogue_utils import DialogueFormatter, DialogueMatcher


class BaseDialogueHandler(ABC):
    """
    基础对话处理器抽象类
    
    定义所有处理器必须实现的基本接口。
    """
    
    def __init__(self):
        """初始化处理器"""
        self.logger = logging.getLogger(self.__class__.__name__)
        self.formatter = DialogueFormatter()
    
    @abstractmethod
    def get_dialogue_examples(self, persona_config: Dict[str, Any], attributes: Dict[str, Any] = None) -> str:
        """
        获取对话示例
        
        Args:
            persona_config: 角色配置
            attributes: 角色属性
            
        Returns:
            str: 格式化的对话示例
        """
        pass
    
    @abstractmethod
    def validate_config(self, persona_config: Dict[str, Any]) -> bool:
        """
        验证配置有效性
        
        Args:
            persona_config: 角色配置
            
        Returns:
            bool: 是否有效
        """
        pass
    
    @abstractmethod
    def get_current_state(self, persona_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取当前状态
        
        Args:
            persona_config: 角色配置
            
        Returns:
            Dict[str, Any]: 当前状态信息
        """
        pass


class LegacyHandler(BaseDialogueHandler):
    """
    传统模式处理器
    
    处理无属性配置的传统角色。
    """
    
    def get_dialogue_examples(self, persona_config: Dict[str, Any], attributes: Dict[str, Any] = None) -> str:
        """
        传统模式不提供对话示例
        
        Args:
            persona_config: 角色配置
            attributes: 角色属性（忽略）
            
        Returns:
            str: 空字符串
        """
        return ""
    
    def validate_config(self, persona_config: Dict[str, Any]) -> bool:
        """
        验证传统模式配置
        
        Args:
            persona_config: 角色配置
            
        Returns:
            bool: 是否有效
        """
        return "prompt" in persona_config
    
    def get_current_state(self, persona_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取传统模式状态
        
        Args:
            persona_config: 角色配置
            
        Returns:
            Dict[str, Any]: 状态信息
        """
        return {
            "handler_type": "legacy",
            "has_attributes": False,
            "has_dialogue_matrix": False,
            "status": "传统模式，无动态对话功能"
        }


class EnhancedHandler(BaseDialogueHandler):
    """
    增强模式处理器

    处理有基础属性和对话示例的角色。
    支持新的多维属性对话系统。
    """

    def __init__(self):
        """初始化增强处理器"""
        super().__init__()
        self.matcher = DialogueMatcher()

    def get_dialogue_examples(self, persona_config: Dict[str, Any], attributes: Dict[str, Any] = None) -> str:
        """
        获取增强模式对话示例（支持多维属性）

        Args:
            persona_config: 角色配置
            attributes: 角色属性

        Returns:
            str: 格式化的对话示例
        """
        try:
            # 获取对话示例配置
            dialogue_examples = persona_config.get("dialogue_examples", {})

            if not dialogue_examples:
                self.logger.debug("未找到对话示例配置")
                return ""

            # 设置属性定义（从角色配置中获取）
            attribute_definitions = persona_config.get("attribute_definitions", {})
            self.matcher.set_attribute_definitions(attribute_definitions)

            # 使用新的匹配算法获取示例
            matched_examples = self.matcher.match_dialogue_examples(dialogue_examples, attributes)

            if matched_examples:
                return self.formatter.format_examples_for_prompt(matched_examples, "enhanced", persona_config)

            self.logger.debug("未匹配到对话示例")
            return ""

        except Exception as e:
            self.logger.error(f"生成增强模式对话示例失败: {e}")
            return ""

    def validate_config(self, persona_config: Dict[str, Any]) -> bool:
        """
        验证增强模式配置
        
        Args:
            persona_config: 角色配置
            
        Returns:
            bool: 是否有效
        """
        if "dynamic_attributes" not in persona_config:
            return False
        
        dynamic_attributes = persona_config["dynamic_attributes"]
        return isinstance(dynamic_attributes, dict) and len(dynamic_attributes) > 0
    
    def get_current_state(self, persona_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取增强模式状态
        
        Args:
            persona_config: 角色配置
            
        Returns:
            Dict[str, Any]: 状态信息
        """
        dynamic_attributes = persona_config.get("dynamic_attributes", {})
        
        return {
            "handler_type": "enhanced",
            "has_attributes": True,
            "attribute_count": len(dynamic_attributes),
            "attribute_names": list(dynamic_attributes.keys()),
            "has_dialogue_matrix": False,
            "status": "增强模式，有基础属性支持"
        }


class AdvancedHandler(BaseDialogueHandler):
    """
    高级模式处理器

    处理有完整多维属性对话系统的角色。
    支持新的配置驱动多维属性匹配算法。
    """

    def __init__(self):
        """初始化高级处理器"""
        super().__init__()
        self.matcher = DialogueMatcher()

    def get_dialogue_examples(self, persona_config: Dict[str, Any], attributes: Dict[str, Any] = None) -> str:
        """
        获取多维属性对话示例

        Args:
            persona_config: 角色配置
            attributes: 角色属性

        Returns:
            str: 格式化的对话示例
        """
        try:
            # 优先使用新的对话示例格式
            dialogue_examples = persona_config.get("dialogue_examples")
            if dialogue_examples:
                return self._handle_new_dialogue_format(dialogue_examples, attributes, persona_config)

            # 回退到旧的对话矩阵格式
            dialogue_matrix = persona_config.get("dialogue_matrix")
            if dialogue_matrix:
                return self._handle_legacy_dialogue_matrix(dialogue_matrix, attributes, persona_config)

            self.logger.debug("未找到任何对话示例配置")
            return ""

        except Exception as e:
            self.logger.error(f"生成高级模式对话示例失败: {e}")
            return ""

    def _handle_new_dialogue_format(self, dialogue_examples: Dict[str, Any], attributes: Dict[str, Any], persona_config: Dict[str, Any]) -> str:
        """
        处理新的对话示例格式（多维属性）

        Args:
            dialogue_examples: 新的对话示例配置
            attributes: 角色属性
            persona_config: 角色配置

        Returns:
            str: 格式化的对话示例
        """
        try:
            # 设置属性定义
            attribute_definitions = persona_config.get("attribute_definitions", {})
            self.matcher.set_attribute_definitions(attribute_definitions)

            # 使用新的匹配算法
            matched_examples = self.matcher.match_dialogue_examples(dialogue_examples, attributes)

            if matched_examples:
                return self.formatter.format_examples_for_prompt(matched_examples, "advanced", persona_config) # 保持对formatter的调用

            return ""

        except Exception as e:
            self.logger.error(f"处理新对话格式失败: {e}")
            return ""

    def _handle_legacy_dialogue_matrix(self, dialogue_matrix: Dict[str, Any], attributes: Dict[str, Any], persona_config: Dict[str, Any]) -> str:
        """
        处理旧的对话矩阵格式（向后兼容）

        Args:
            dialogue_matrix: 旧的对话矩阵配置
            attributes: 角色属性
            persona_config: 角色配置

        Returns:
            str: 格式化的对话示例
        """
        try:
            # 使用旧的匹配逻辑
            matching_examples = self._get_matching_examples(persona_config, attributes or {})

            if matching_examples:
                return self.formatter.format_examples_for_prompt(matching_examples, "advanced", persona_config) # 保持对formatter的调用

            return ""

        except Exception as e:
            self.logger.error(f"处理旧对话矩阵失败: {e}")
            return ""
    
    def validate_config(self, persona_config: Dict[str, Any]) -> bool:
        """
        验证高级模式配置
        
        Args:
            persona_config: 角色配置
            
        Returns:
            bool: 是否有效
        """
        if "dialogue_matrix" not in persona_config:
            return False
        
        dialogue_matrix = persona_config["dialogue_matrix"]
        return isinstance(dialogue_matrix, dict) and len(dialogue_matrix) > 0
    
    def get_current_state(self, persona_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取高级模式状态
        
        Args:
            persona_config: 角色配置
            
        Returns:
            Dict[str, Any]: 状态信息
        """
        dialogue_matrix = persona_config.get("dialogue_matrix", {})
        dynamic_attributes = persona_config.get("dynamic_attributes", {})
        
        return {
            "handler_type": "advanced",
            "has_attributes": True,
            "has_dialogue_matrix": True,
            "matrix_states": len(dialogue_matrix),
            "state_names": list(dialogue_matrix.keys()),
            "attribute_count": len(dynamic_attributes),
            "status": "高级模式，完整三维矩阵对话支持"
        }
    
    def _get_matching_examples(self, persona_config: Dict[str, Any], attributes: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        根据属性获取匹配的对话示例
        
        Args:
            dialogue_matrix: 对话矩阵配置
            attributes: 角色属性
            
        Returns:
            List[Dict[str, str]]: 匹配的示例列表
        """
        try:
            dialogue_matrix = persona_config.get("dialogue_matrix")
            dynamic_attributes_config = persona_config.get("dynamic_attributes")

            if not dialogue_matrix or not dynamic_attributes_config:
                self.logger.warning("缺少 dialogue_matrix 或 dynamic_attributes 配置，无法进行高级匹配。")
                return []

            if not attributes:
                # 如果没有属性，随机返回一个状态的示例
                random_state_key = random.choice(list(dialogue_matrix.keys()))
                return dialogue_matrix[random_state_key].get("examples", [])

            # 1. 动态构建解析规则：从 dynamic_attributes 配置中提取 levels
            # level_rules 将是 {'好感度': {'低': [0, 33], '高': [67, 100]}, '欲望度': ...}
            level_rules = {}
            for attr_name, attr_config in dynamic_attributes_config.items():
                if "levels" in attr_config and isinstance(attr_config["levels"], dict):
                    level_rules[attr_name] = attr_config["levels"]

            if not level_rules:
                self.logger.error("dynamic_attributes 中未定义任何 'levels'，无法解析状态键。")
                return []

            best_match_state = None
            min_distance = float('inf')

            # 2. 遍历所有状态，动态解析并计算距离
            for state_key, state_data in dialogue_matrix.items():
                parts = state_key.split('_')
                state_ranges = {} # 存储解析出的当前状态的属性范围, e.g., {'好感度': [67, 100], '欲望度': [0, 33]}

                # 动态解析 state_key, e.g., "高好感度"
                for part in parts:
                    found_rule = False
                    for attr_name, levels in level_rules.items():
                        for level_word, value_range in levels.items():
                            if part == f"{level_word}{attr_name}":
                                state_ranges[attr_name] = value_range
                                found_rule = True
                                break
                        if found_rule:
                            break
                
                if not state_ranges:
                    self.logger.debug(f"无法从状态键 '{state_key}' 解析属性，跳过。")
                    continue

                # 3. 计算距离
                distance = 0
                matched_attrs = 0
                for attr_key, current_value in attributes.items():
                    if attr_key in state_ranges:
                        matched_attrs += 1
                        state_value_range = state_ranges[attr_key]
                        
                        if state_value_range[0] <= current_value <= state_value_range[1]:
                            distance += 0
                        elif current_value < state_value_range[0]:
                            distance += (state_value_range[0] - current_value) ** 2
                        else:
                            distance += (current_value - state_value_range[1]) ** 2
                
                if matched_attrs == 0:
                    distance = float('inf')

                if distance < min_distance:
                    min_distance = distance
                    best_match_state = state_key

            if best_match_state:
                self.logger.info(f"动态匹配成功: 属性 {attributes} -> 最佳状态 '{best_match_state}'")
                return dialogue_matrix[best_match_state].get("examples", [])

        except Exception as e:
            self.logger.error(f"匹配对话示例失败: {e}")
            return []


class GameHandler(BaseDialogueHandler):
    """
    游戏化模式处理器（预留）
    
    处理完整游戏化功能的角色。
    """
    
    def get_dialogue_examples(self, persona_config: Dict[str, Any], attributes: Dict[str, Any] = None) -> str:
        """
        获取游戏化对话示例

        Args:
            persona_config: 角色配置
            attributes: 角色属性

        Returns:
            str: 格式化的对话示例
        """
        # 游戏化模式暂未实现，返回高级模式的示例
        advanced_handler = AdvancedHandler()
        return advanced_handler.get_dialogue_examples(persona_config, attributes)
    
    def validate_config(self, persona_config: Dict[str, Any]) -> bool:
        """
        验证游戏化模式配置
        
        Args:
            persona_config: 角色配置
            
        Returns:
            bool: 是否有效
        """
        # 游戏化模式需要状态矩阵配置
        return "state_matrix" in persona_config
    
    def get_current_state(self, persona_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取游戏化模式状态
        
        Args:
            persona_config: 角色配置
            
        Returns:
            Dict[str, Any]: 状态信息
        """
        return {
            "handler_type": "game",
            "has_attributes": True,
            "has_dialogue_matrix": True,
            "has_state_matrix": True,
            "status": "游戏化模式（预留），完整游戏化功能支持"
        }
