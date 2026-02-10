#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
对话工具模块

包含对话匹配、格式化、注入等工具函数。
支持完全配置驱动的多维属性对话系统。
"""

import logging
import random
import re
from typing import Dict, Any, List, Optional, Tuple


class DialogueMatcher:
    """
    对话匹配器

    负责根据属性状态匹配最合适的对话示例。
    支持多维属性组合和完全配置驱动的匹配算法。
    """

    def __init__(self):
        """初始化对话匹配器"""
        self.logger = logging.getLogger(__name__)
        self.attribute_definitions = {}

    def set_attribute_definitions(self, attribute_definitions: Dict[str, Any]):
        """
        设置属性定义（从配置文件加载）

        Args:
            attribute_definitions: 属性定义配置
        """
        self.attribute_definitions = attribute_definitions or {}
        self.logger.info(f"加载属性定义: {list(self.attribute_definitions.keys())}")

    def match_dialogue_examples(self, dialogue_examples: Dict[str, Any], attributes: Dict[str, Any] = None) -> List[Dict[str, str]]:
        """
        根据属性匹配对话示例（支持多维属性组合）

        Args:
            dialogue_examples: 对话示例配置（支持多维组合键）
            attributes: 角色属性

        Returns:
            List[Dict[str, str]]: 匹配的对话示例列表
        """
        try:
            if not dialogue_examples:
                self.logger.warning("对话示例配置为空")
                return []

            # 如果没有属性，返回随机示例
            if not attributes:
                return self._get_random_examples(dialogue_examples)

            # 多维属性智能匹配
            best_match = self._find_best_attribute_match(dialogue_examples, attributes)

            if best_match:
                examples = best_match.get("examples", [])
                self.logger.info(f"找到匹配示例组: {len(examples)}个示例")
                return examples

            self.logger.warning("未找到匹配的对话示例组")
            return []

        except Exception as e:
            self.logger.error(f"匹配对话示例失败: {e}")
            return []

    def _get_random_examples(self, dialogue_examples: Dict[str, Any], max_count: int = 3) -> List[Dict[str, str]]:
        """
        获取随机对话示例

        Args:
            dialogue_examples: 对话示例配置
            max_count: 最大数量

        Returns:
            List[Dict[str, str]]: 随机示例列表
        """
        try:
            all_examples = []

            # 收集所有示例（支持嵌套结构）
            for key, value in dialogue_examples.items():
                if isinstance(value, dict):
                    # 检查是否有examples字段
                    if "examples" in value:
                        all_examples.extend(value["examples"])
                    else:
                        # 递归处理嵌套结构
                        for sub_key, sub_value in value.items():
                            if isinstance(sub_value, list):
                                all_examples.extend(sub_value)
                elif isinstance(value, list):
                    # 直接是示例列表
                    all_examples.extend(value)

            if not all_examples:
                return []

            # 随机选择
            if len(all_examples) <= max_count:
                return all_examples
            else:
                return random.sample(all_examples, max_count)

        except Exception as e:
            self.logger.error(f"获取随机示例失败: {e}")
            return []

    def _find_best_attribute_match(self, dialogue_examples: Dict[str, Any], attributes: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        寻找最佳属性匹配（多维属性智能匹配算法）

        Args:
            dialogue_examples: 对话示例配置
            attributes: 当前属性值

        Returns:
            Dict[str, Any]: 最佳匹配的示例组
        """
        try:
            if not attributes:
                return None

            best_match = None
            best_score = -1
            best_key = None

            # 递归查找所有可能的匹配（深度优先搜索）
            def search_nested(dialogue_dict, path=""):
                nonlocal best_match, best_score, best_key

                for key, value in dialogue_dict.items():
                    current_path = f"{path}.{key}" if path else key

                    if isinstance(value, dict):
                        # 检查是否有examples字段
                        if "examples" in value:
                            # 这是叶子节点，计算匹配分数
                            score = self._calculate_match_score(key, attributes, value)
                            if score > best_score:
                                best_score = score
                                best_match = value
                                best_key = current_path
                        else:
                            # 继续递归搜索
                            search_nested(value, current_path)
                    elif isinstance(value, list):
                        # 直接是示例列表，计算匹配分数
                        score = self._calculate_match_score(key, attributes, {"examples": value})
                        if score > best_score:
                            best_score = score
                            best_match = {"examples": value}
                            best_key = current_path

            search_nested(dialogue_examples)

            if best_match:
                self.logger.info(f"最佳匹配: {best_key}, 分数: {best_score:.3f}")
                return best_match

            return None

        except Exception as e:
            self.logger.error(f"寻找最佳匹配失败: {e}")
            return None

    def _generate_combination_keys(self, attributes: Dict[str, Any]) -> List[str]:
        """
        生成多维属性组合键

        Args:
            attributes: 属性字典

        Returns:
            List[str]: 所有可能的多维组合键
        """
        try:
            attr_names = list(attributes.keys())

            if not attr_names:
                return []

            # 生成所有可能的多维组合（从高维到低维）
            combination_keys = []

            # 三维组合
            if len(attr_names) >= 3:
                for i in range(len(attr_names)):
                    for j in range(i + 1, len(attr_names)):
                        for k in range(j + 1, len(attr_names)):
                            key = f"{attr_names[i]}_{attr_names[j]}_{attr_names[k]}"
                            combination_keys.append(key)

            # 双维组合
            if len(attr_names) >= 2:
                for i in range(len(attr_names)):
                    for j in range(i + 1, len(attr_names)):
                        key = f"{attr_names[i]}_{attr_names[j]}"
                        combination_keys.append(key)

            # 单维属性
            for attr_name in attr_names:
                combination_keys.append(attr_name)

            # 添加原始键格式（向后兼容）
            combination_keys.extend([f"{k}_" for k in attr_names])

            self.logger.debug(f"生成的组合键: {combination_keys}")
            return combination_keys

        except Exception as e:
            self.logger.error(f"生成组合键失败: {e}")
            return []

    def _calculate_match_score(self, combination_key: str, attributes: Dict[str, Any], example_group: Dict[str, Any]) -> float:
        """
        计算属性组合匹配分数

        Args:
            combination_key: 组合键（如 "0-49_61-100_61-100"）
            attributes: 当前属性值
            example_group: 示例组配置

        Returns:
            float: 匹配分数（0-1，1为完全匹配）
        """
        try:
            # 1. 确定组合键涉及的属性
            # 假设 dialogue_examples 的顶层键是属性名
            # 对于 '好感度_欲望度' 这样的键，我们需要识别出 '好感度' 和 '欲望度'
            # 这是一个简化处理，假设组合键的顺序与顶层属性键的顺序一致
            # 一个更健壮的方法是让配置本身更结构化，但为了兼容现有配置，我们这样做
            attr_names_in_key = [name for name in self.attribute_definitions if name in combination_key]
            if not attr_names_in_key:
                # 如果组合键中不包含任何已知属性名（例如，它就是 '0-49' 这种格式），
                # 我们假设它只与第一个定义的属性相关
                attr_names_in_key = list(self.attribute_definitions.keys())[:1]

            # 2. 解析组合键中的数值区间
            range_parts = combination_key.split('_')
            total_score = 0.0
            matched_attrs = 0

            for i, part in enumerate(range_parts):
                if not part or i >= len(attr_names_in_key):
                    continue

                # 解析数值区间（如 "0-49"）
                range_match = re.match(r'(\d+)-(\d+)', part)
                if range_match:
                    min_val, max_val = int(range_match.group(1)), int(range_match.group(2))
                    attr_name = attr_names_in_key[i]
                    current_value = attributes.get(attr_name)

                    if current_value is not None:
                        matched_attrs += 1
                        if min_val <= current_value <= max_val:
                            total_score += 1.0  # 完全匹配
                        else:
                            # 计算距离分数
                            distance = (
                                (min_val - current_value)
                                if current_value < min_val
                                else (current_value - max_val)
                            )
                            # 归一化距离分数
                            max_distance = 100  # 假设属性范围是100
                            interval_score = max(0, 1 - (distance / max_distance))
                            total_score += interval_score

                        matched_attrs += 1

            # 返回平均分数
            if matched_attrs > 0:
                avg_score = total_score / matched_attrs
                self.logger.debug(f"组合键 '{combination_key}' (涉及属性: {attr_names_in_key}) 匹配分数: {avg_score:.3f}")
                return avg_score

            return 0.0

        except Exception as e:
            self.logger.error(f"计算匹配分数失败: {e}")
            return 0.0
    
    def _select_random_examples(self, examples: List[Dict[str, str]], max_count: int = 3) -> List[Dict[str, str]]:
        """
        随机选择对话示例
        
        Args:
            examples: 所有可用示例
            max_count: 最大选择数量
            
        Returns:
            List[Dict[str, str]]: 选择的示例列表
        """
        try:
            if len(examples) <= max_count:
                return examples
            else:
                return random.sample(examples, max_count)
            
        except Exception as e:
            self.logger.error(f"随机选择示例失败: {e}")
            return examples[:max_count] if examples else []
    
    def match_by_state_key(self, dialogue_matrix: Dict[str, Any], state_key: str) -> List[Dict[str, str]]:
        """
        根据状态键精确匹配对话示例
        
        Args:
            dialogue_matrix: 对话矩阵配置
            state_key: 状态键
            
        Returns:
            List[Dict[str, str]]: 匹配的对话示例列表
        """
        try:
            if state_key in dialogue_matrix:
                state_data = dialogue_matrix[state_key]
                return state_data.get("examples", [])
            else:
                self.logger.warning(f"状态键 {state_key} 在对话矩阵中不存在")
                return []
            
        except Exception as e:
            self.logger.error(f"根据状态键匹配示例失败: {e}")
            return []


class DialogueFormatter:
    """
    对话格式化器

    负责将对话示例格式化为适合注入到提示词的格式。
    """

    def __init__(self):
        """初始化对话格式化器"""
        self.logger = logging.getLogger(__name__)

    def _replace_names_in_examples(self, examples: List[Dict[str, str]], persona_config: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        根据角色配置替换对话示例中的称呼

        Args:
            examples: 原始对话示例列表
            persona_config: 角色配置

        Returns:
            List[Dict[str, str]]: 替换后的对话示例列表
        """
        try:
            # 从角色配置中获取称呼信息
            metadata = persona_config.get("metadata", {})
            assistant_name = metadata.get("assistant_name", "助手")
            user_nickname = metadata.get("user_nickname", "用户")
            user_name = metadata.get("user_name", "用户")

            # 优先使用昵称，如果没有则使用正式名称
            user_display_name = user_nickname if user_nickname != "用户" else user_name

            replaced_examples = []
            for example in examples:
                # 替换示例内容中的称呼
                user_content = example["user"]
                assistant_content = example["assistant"]

                # 替换各种可能的称呼变体
                user_content = user_content.replace("用户", user_display_name)
                user_content = user_content.replace("助手", assistant_name)  # 以防用户消息中也提到助手

                assistant_content = assistant_content.replace("助手", assistant_name)
                assistant_content = assistant_content.replace("用户", user_display_name)  # 以防助手消息中也提到用户

                replaced_example = {
                    "user": user_content,
                    "assistant": assistant_content
                }
                replaced_examples.append(replaced_example)

            self.logger.debug(f"称呼替换完成: 用户='{user_display_name}', 助手='{assistant_name}'")
            return replaced_examples

        except Exception as e:
            self.logger.error(f"称呼替换失败: {e}")
            return examples
    
    def format_examples_for_prompt(self, examples: List[Dict[str, str]], level: str = "advanced", persona_config: Dict[str, Any] = None) -> str:
        """
        格式化对话示例用于提示词注入

        Args:
            examples: 对话示例列表
            level: 兼容性级别
            persona_config: 角色配置（用于称呼替换）

        Returns:
            str: 格式化的示例文本
        """
        try:
            if not examples:
                return ""

            # 如果提供了角色配置，进行称呼替换
            if persona_config:
                examples = self._replace_names_in_examples(examples, persona_config)

            # 提前获取称呼，用于格式化
            metadata = persona_config.get("metadata", {}) if persona_config else {}
            assistant_name = metadata.get("assistant_name", "助手")
            user_nickname = metadata.get("user_nickname", "用户")
            user_name = metadata.get("user_name", "用户")
            user_display_name = user_nickname if user_nickname and user_nickname != "用户" else user_name

            if level == "legacy":
                return self._format_legacy_examples(examples, user_display_name, assistant_name)
            elif level == "simple" or level == "enhanced": # enhanced模式使用simple格式
                return self._format_simple_examples(examples, user_display_name, assistant_name)
            elif level == "advanced":
                return self._format_advanced_examples(examples, user_display_name, assistant_name)
            elif level == "game":
                return self._format_game_examples(examples, user_display_name, assistant_name)
            else:
                return self._format_advanced_examples(examples, user_display_name, assistant_name)

        except Exception as e:
            self.logger.error(f"格式化对话示例失败: {e}")
            return ""
    
    def _format_legacy_examples(self, examples: List[Dict[str, str]], user_name: str, assistant_name: str) -> str:
        """
        格式化传统模式示例（简洁版）
        
        Args:
            examples: 对话示例列表
            user_name: 用户称呼
            assistant_name: 助手称呼
            
        Returns:
            str: 格式化的文本
        """
        if not examples:
            return ""
        
        lines = ["--- 对话示例 ---"]
        for i, example in enumerate(examples, 1):
            # 传统模式下，称呼可能不重要，但为了统一还是加上
            lines.append(f"示例{i}: {user_name}: {example['user']} -> {assistant_name}: {example['assistant']}")
        
        return "\n".join(lines)
    
    def _format_simple_examples(self, examples: List[Dict[str, str]], user_name: str, assistant_name: str) -> str:
        """
        格式化简单模式示例
        
        Args:
            examples: 对话示例列表
            user_name: 用户称呼
            assistant_name: 助手称呼
            
        Returns:
            str: 格式化的文本
        """
        if not examples:
            return ""
        
        lines = ["--- 动态对话示例 ---"]
        lines.append("以下是参考对话示例，请根据当前状态调整你的回应风格：")
        lines.append("")
        
        for i, example in enumerate(examples, 1):
            lines.append(f"示例 {i}:")
            lines.append(f"{user_name}: {example['user']}")
            lines.append(f"{assistant_name}: {example['assistant']}")
            lines.append("")
        
        return "\n".join(lines)
    
    def _format_advanced_examples(self, examples: List[Dict[str, str]], user_name: str, assistant_name: str) -> str:
        """
        格式化高级模式示例（三维矩阵）
        
        Args:
            examples: 对话示例列表
            user_name: 用户称呼
            assistant_name: 助手称呼
            
        Returns:
            str: 格式化的文本
        """
        if not examples:
            return ""
        
        lines = ["--- 动态对话示例（三维矩阵） ---"]
        lines.append("以下是根据当前情感状态匹配的对话示例，请参考这些示例来调整你的对话风格和情感表达：")
        lines.append("")
        
        for i, example in enumerate(examples, 1):
            lines.append(f"示例 {i}:")
            lines.append(f"{user_name}: {example['user']}")
            lines.append(f"{assistant_name}: {example['assistant']}")
            lines.append("")
        
        return "\n".join(lines)
    
    def _format_game_examples(self, examples: List[Dict[str, str]], user_name: str, assistant_name: str) -> str:
        """
        格式化游戏化模式示例（预留）
        
        Args:
            examples: 对话示例列表
            user_name: 用户称呼
            assistant_name: 助手称呼
            
        Returns:
            str: 格式化的文本
        """
        # 游戏化模式暂未实现，返回高级模式格式
        return self._format_advanced_examples(examples, user_name, assistant_name)
    
    def format_state_description(self, state_key: str, state_data: Dict[str, Any]) -> str:
        """
        格式化状态描述
        
        Args:
            state_key: 状态键
            state_data: 状态数据
            
        Returns:
            str: 格式化的状态描述
        """
        try:
            description = state_data.get("description", "无描述")
            return f"状态: {state_key} - {description}"
            
        except Exception as e:
            self.logger.error(f"格式化状态描述失败: {e}")
            return f"状态: {state_key}"
