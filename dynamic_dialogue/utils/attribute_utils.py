#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
属性工具模块

包含属性验证、计算、插值等工具函数。
"""

import logging
from typing import Dict, Any, List, Optional


class AttributeValidator:
    """
    属性验证器
    
    负责验证属性配置和值的有效性。
    """
    
    def __init__(self):
        """初始化属性验证器"""
        self.logger = logging.getLogger(__name__)
    
    def validate_attribute_config(self, attr_name: str, attr_config: Dict[str, Any]) -> bool:
        """
        验证单个属性配置
        
        Args:
            attr_name: 属性名称
            attr_config: 属性配置
            
        Returns:
            bool: 是否有效
        """
        try:
            # 检查必需字段
            required_fields = ["description", "initial_value"]
            for field in required_fields:
                if field not in attr_config:
                    self.logger.error(f"属性 {attr_name} 缺少必需字段: {field}")
                    return False
            
            # 验证初始值
            initial_value = attr_config["initial_value"]
            if not isinstance(initial_value, (int, float)):
                self.logger.error(f"属性 {attr_name} 的初始值必须是数字")
                return False
            
            # 验证范围配置
            if "range" in attr_config:
                range_config = attr_config["range"]
                if not isinstance(range_config, (list, tuple)) or len(range_config) != 2:
                    self.logger.error(f"属性 {attr_name} 的范围配置格式错误")
                    return False
                
                min_val, max_val = range_config
                if min_val >= max_val:
                    self.logger.error(f"属性 {attr_name} 的范围配置无效: {min_val} >= {max_val}")
                    return False
                
                if not (min_val <= initial_value <= max_val):
                    self.logger.error(f"属性 {attr_name} 的初始值 {initial_value} 超出范围 [{min_val}, {max_val}]")
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"验证属性 {attr_name} 配置失败: {e}")
            return False
    
    def validate_attribute_value(self, attr_name: str, value: Any, attr_config: Dict[str, Any]) -> bool:
        """
        验证属性值
        
        Args:
            attr_name: 属性名称
            value: 属性值
            attr_config: 属性配置
            
        Returns:
            bool: 是否有效
        """
        try:
            if not isinstance(value, (int, float)):
                self.logger.error(f"属性 {attr_name} 的值必须是数字")
                return False
            
            # 检查范围
            range_config = attr_config.get("range", (0, 100))
            min_val, max_val = range_config
            
            if not (min_val <= value <= max_val):
                self.logger.warning(f"属性 {attr_name} 的值 {value} 超出范围 [{min_val}, {max_val}]")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"验证属性 {attr_name} 值失败: {e}")
            return False


class AttributeCalculator:
    """
    属性计算器
    
    负责属性值的计算和插值。
    """
    
    def __init__(self):
        """初始化属性计算器"""
        self.logger = logging.getLogger(__name__)
    
    def calculate_attribute_change(self, current_value: float, change_amount: float, attr_config: Dict[str, Any]) -> float:
        """
        计算属性变化后的值
        
        Args:
            current_value: 当前值
            change_amount: 变化量
            attr_config: 属性配置
            
        Returns:
            float: 变化后的值
        """
        try:
            new_value = current_value + change_amount
            
            # 获取范围限制
            range_config = attr_config.get("range", (0, 100))
            min_val, max_val = range_config
            
            # 限制在范围内
            new_value = max(min_val, min(max_val, new_value))
            
            return new_value
            
        except Exception as e:
            self.logger.error(f"计算属性变化失败: {e}")
            return current_value
    
    def interpolate_attribute(self, start_value: float, end_value: float, progress: float) -> float:
        """
        插值计算属性值
        
        Args:
            start_value: 起始值
            end_value: 目标值
            progress: 进度 (0.0-1.0)
            
        Returns:
            float: 插值后的值
        """
        try:
            if not (0.0 <= progress <= 1.0):
                self.logger.warning(f"插值进度超出范围: {progress}")
                progress = max(0.0, min(1.0, progress))
            
            return start_value + (end_value - start_value) * progress
            
        except Exception as e:
            self.logger.error(f"插值计算失败: {e}")
            return start_value
    
    def calculate_attribute_level(self, value: float, thresholds: List[float] = None) -> str:
        """
        根据属性值计算等级描述
        
        Args:
            value: 属性值
            thresholds: 等级阈值列表
            
        Returns:
            str: 等级描述
        """
        try:
            if thresholds is None:
                thresholds = [33, 67]  # 默认阈值
            
            if value < thresholds[0]:
                return "低"
            elif value < thresholds[1]:
                return "中等"
            else:
                return "高"
            
        except Exception as e:
            self.logger.error(f"计算属性等级失败: {e}")
            return "未知"
    
    def batch_update_attributes(self, current_attributes: Dict[str, float], updates: Dict[str, float], attribute_configs: Dict[str, Any]) -> Dict[str, float]:
        """
        批量更新属性值
        
        Args:
            current_attributes: 当前属性值
            updates: 更新字典
            attribute_configs: 属性配置字典
            
        Returns:
            Dict[str, float]: 更新后的属性值
        """
        try:
            updated_attributes = current_attributes.copy()
            
            for attr_name, change_amount in updates.items():
                if attr_name in attribute_configs:
                    current_value = current_attributes.get(attr_name, attribute_configs[attr_name].get("initial_value", 0))
                    new_value = self.calculate_attribute_change(current_value, change_amount, attribute_configs[attr_name])
                    updated_attributes[attr_name] = new_value
            
            return updated_attributes
            
        except Exception as e:
            self.logger.error(f"批量更新属性失败: {e}")
            return current_attributes
