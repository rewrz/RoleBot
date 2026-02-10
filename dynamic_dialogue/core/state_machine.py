#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
状态机模块

包含属性状态引擎和状态转换逻辑。
"""

import logging
from typing import Dict, Any, List, Optional


class AttributeStateEngine:
    """
    属性状态引擎
    
    负责管理角色属性和状态转换。
    """
    
    def __init__(self):
        """初始化属性状态引擎"""
        self.logger = logging.getLogger(__name__)
    
    def calculate_attribute_level(self, value: float, thresholds: List[float]) -> int:
        """
        根据属性值和阈值计算等级
        
        Args:
            value: 属性值
            thresholds: 等级阈值列表
            
        Returns:
            int: 等级（0-低，1-中，2-高）
        """
        if value < thresholds[0]:
            return 0  # 低
        elif value < thresholds[1]:
            return 1  # 中
        else:
            return 2  # 高
    
    def get_state_key(self, attributes: Dict[str, Any], attribute_names: List[str]) -> str:
        """
        根据属性值生成状态键
        
        Args:
            attributes: 属性字典
            attribute_names: 属性名称列表
            
        Returns:
            str: 状态键，如 "高好感度_低欲望度_高快感度"
        """
        try:
            levels = []
            
            for attr_name in attribute_names:
                if attr_name in attributes:
                    value = attributes[attr_name]
                    # 使用通用阈值：0-33低，34-66中，67-100高
                    if value < 34:
                        levels.append("低" + attr_name)
                    elif value < 67:
                        levels.append("中等" + attr_name)
                    else:
                        levels.append("高" + attr_name)
                else:
                    levels.append("未知" + attr_name)
            
            return "_".join(levels)
            
        except Exception as e:
            self.logger.error(f"生成状态键失败: {e}")
            return "未知状态"
    
    def validate_attributes(self, attributes: Dict[str, Any], attribute_configs: Dict[str, Any]) -> bool:
        """
        验证属性值的有效性
        
        Args:
            attributes: 属性值字典
            attribute_configs: 属性配置字典
            
        Returns:
            bool: 是否有效
        """
        try:
            for attr_name, config in attribute_configs.items():
                if attr_name in attributes:
                    value = attributes[attr_name]
                    range_config = config.get("range", (0, 100))
                    min_val, max_val = range_config
                    
                    if not (min_val <= value <= max_val):
                        self.logger.warning(f"属性 {attr_name} 值 {value} 超出范围 [{min_val}, {max_val}]")
                        return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"验证属性失败: {e}")
            return False
    
    def normalize_attributes(self, attributes: Dict[str, Any], attribute_configs: Dict[str, Any]) -> Dict[str, Any]:
        """
        标准化属性值
        
        Args:
            attributes: 属性值字典
            attribute_configs: 属性配置字典
            
        Returns:
            Dict[str, Any]: 标准化后的属性值
        """
        try:
            normalized = {}
            
            for attr_name, config in attribute_configs.items():
                value = attributes.get(attr_name, config.get("initial_value", 0))
                range_config = config.get("range", (0, 100))
                min_val, max_val = range_config
                
                # 限制在范围内
                normalized_value = max(min_val, min(max_val, value))
                normalized[attr_name] = normalized_value
            
            return normalized
            
        except Exception as e:
            self.logger.error(f"标准化属性失败: {e}")
            return attributes
