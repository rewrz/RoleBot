#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
动态对话引擎核心模块

包含兼容性引擎和主引擎，负责协调各个组件的工作。
"""

import logging
import hashlib
import time
import json
from typing import Dict, List, Optional, Any
from collections import OrderedDict
from enum import Enum
from ..utils.compatibility_utils import CompatibilityDetector
from ..utils.attribute_utils import AttributeValidator, AttributeCalculator
from ..utils.dialogue_utils import DialogueMatcher, DialogueFormatter
from .handlers import (
    BaseDialogueHandler,
    LegacyHandler,
    EnhancedHandler,
    AdvancedHandler,
    GameHandler
)


class LogLevel(Enum):
    """日志级别枚举"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class ErrorSeverity(Enum):
    """错误严重程度枚举"""
    LOW = "LOW"           # 轻微错误，不影响功能
    MEDIUM = "MEDIUM"     # 中等错误，部分功能受影响
    HIGH = "HIGH"         # 严重错误，功能降级
    CRITICAL = "CRITICAL" # 致命错误，系统无法工作


class FallbackMode(Enum):
    """降级模式枚举"""
    NORMAL = "NORMAL"           # 正常模式
    DEGRADED = "DEGRADED"       # 降级模式（缓存失效时）
    LEGACY = "LEGACY"          # 传统模式（处理器失效时）
    DISABLED = "DISABLED"       # 禁用模式（系统故障时）


class ErrorHandler:
    """
    错误处理和降级管理器

    提供结构化错误处理、自动恢复和优雅降级功能。
    """

    def __init__(self):
        """初始化错误处理器"""
        self.logger = logging.getLogger(__name__)
        self.error_log = []
        self.fallback_mode = FallbackMode.NORMAL
        self.max_error_log_size = 1000
        self.auto_recovery_attempts = {}
        self.max_recovery_attempts = 3

    def log_error(self, error: Exception, context: Dict[str, Any], severity: ErrorSeverity = ErrorSeverity.MEDIUM):
        """记录结构化错误日志

        Args:
            error: 异常对象
            context: 错误上下文信息
            severity: 错误严重程度
        """
        error_entry = {
            'timestamp': time.time(),
            'error_type': type(error).__name__,
            'error_message': str(error),
            'severity': severity.value,
            'context': context,
            'traceback': getattr(error, '__traceback__', None)
        }

        # 添加到错误日志
        self.error_log.append(error_entry)

        # 限制日志大小
        if len(self.error_log) > self.max_error_log_size:
            self.error_log = self.error_log[-self.max_error_log_size:]

        # 结构化日志记录
        log_data = {
            'operation': context.get('operation', 'unknown'),
            'persona_name': context.get('persona_name', 'unknown'),
            'severity': severity.value,
            'error': str(error)
        }

        if severity == ErrorSeverity.CRITICAL:
            self.logger.critical(f"严重错误: {json.dumps(log_data, ensure_ascii=False)}")
        elif severity == ErrorSeverity.HIGH:
            self.logger.error(f"错误: {json.dumps(log_data, ensure_ascii=False)}")
        elif severity == ErrorSeverity.MEDIUM:
            self.logger.warning(f"警告: {json.dumps(log_data, ensure_ascii=False)}")
        else:
            self.logger.info(f"轻微错误: {json.dumps(log_data, ensure_ascii=False)}")

    def should_attempt_recovery(self, operation: str) -> bool:
        """判断是否应该尝试恢复

        Args:
            operation: 操作名称

        Returns:
            bool: 是否应该尝试恢复
        """
        attempts = self.auto_recovery_attempts.get(operation, 0)
        return attempts < self.max_recovery_attempts

    def record_recovery_attempt(self, operation: str, success: bool):
        """记录恢复尝试结果

        Args:
            operation: 操作名称
            success: 是否成功
        """
        if operation not in self.auto_recovery_attempts:
            self.auto_recovery_attempts[operation] = 0

        if success:
            # 成功则重置计数
            self.auto_recovery_attempts[operation] = 0
        else:
            # 失败则增加计数
            self.auto_recovery_attempts[operation] += 1

    def set_fallback_mode(self, mode: FallbackMode, reason: str):
        """设置降级模式

        Args:
            mode: 降级模式
            reason: 降级原因
        """
        old_mode = self.fallback_mode
        self.fallback_mode = mode

        self.logger.warning(f"降级模式切换: {old_mode.value} -> {mode.value}, 原因: {reason}")

        # 如果降级到禁用模式，记录严重错误
        if mode == FallbackMode.DISABLED:
            self.log_error(
                Exception(f"系统降级到禁用模式: {reason}"),
                {'fallback_mode': mode.value, 'reason': reason},
                ErrorSeverity.CRITICAL
            )

    def get_error_summary(self) -> Dict[str, Any]:
        """获取错误摘要

        Returns:
            Dict[str, Any]: 错误统计信息
        """
        if not self.error_log:
            return {'total_errors': 0}

        # 按严重程度统计
        severity_counts = {}
        for entry in self.error_log:
            severity = entry['severity']
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        # 最近错误
        recent_errors = self.error_log[-10:] if len(self.error_log) > 10 else self.error_log

        return {
            'total_errors': len(self.error_log),
            'severity_counts': severity_counts,
            'fallback_mode': self.fallback_mode.value,
            'recent_errors': [
                {
                    'timestamp': entry['timestamp'],
                    'error_type': entry['error_type'],
                    'severity': entry['severity'],
                    'message': entry['error_message']
                }
                for entry in recent_errors
            ]
        }


class CacheManager:
    """
    缓存管理器

    提供多层次缓存机制，包括LRU缓存和TTL缓存。
    """

    def __init__(self, max_size: int = 1000, ttl_seconds: int = 3600):
        """初始化缓存管理器

        Args:
            max_size: 最大缓存条目数
            ttl_seconds: 缓存过期时间（秒）
        """
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.cache = OrderedDict()
        self.access_times = {}
        self.hit_count = 0
        self.miss_count = 0
        self.logger = logging.getLogger(__name__)

    def _make_key(self, key_data: Any) -> str:
        """生成缓存键

        Args:
            key_data: 键数据

        Returns:
            str: 哈希后的键
        """
        key_str = str(key_data)
        return hashlib.md5(key_str.encode()).hexdigest()

    def _is_expired(self, key: str) -> bool:
        """检查缓存是否过期

        Args:
            key: 缓存键

        Returns:
            bool: 是否过期
        """
        if key not in self.access_times:
            return True

        return time.time() - self.access_times[key] > self.ttl_seconds

    def _evict_lru(self):
        """清理最少使用的缓存条目"""
        while len(self.cache) >= self.max_size:
            # 移除最旧的条目（OrderedDict的第一个）
            oldest_key, _ = self.cache.popitem(last=False)
            self.access_times.pop(oldest_key, None)
            self.logger.debug(f"缓存清理: 移除过期条目 {oldest_key}")

    def get(self, key_data: Any) -> Any:
        """获取缓存值

        Args:
            key_data: 键数据

        Returns:
            Any: 缓存值，不存在或过期返回None
        """
        key = self._make_key(key_data)

        if key in self.cache:
            if self._is_expired(key):
                # 过期了，删除
                del self.cache[key]
                del self.access_times[key]
                self.miss_count += 1
                self.logger.debug(f"缓存过期: {key}")
                return None
            else:
                # 更新访问时间
                self.access_times[key] = time.time()
                # 移到最近使用位置
                self.cache.move_to_end(key)
                self.hit_count += 1
                self.logger.debug(f"缓存命中: {key}")
                return self.cache[key]
        else:
            self.miss_count += 1
            self.logger.debug(f"缓存未命中: {key}")
            return None

    def put(self, key_data: Any, value: Any):
        """存入缓存

        Args:
            key_data: 键数据
            value: 值数据
        """
        key = self._make_key(key_data)

        # 如果已存在，先删除
        if key in self.cache:
            del self.cache[key]
            del self.access_times[key]

        # 清理过期条目
        self._evict_lru()

        # 添加新条目
        self.cache[key] = value
        self.access_times[key] = time.time()

        self.logger.debug(f"缓存添加: {key}")

    def clear(self):
        """清除所有缓存"""
        self.cache.clear()
        self.access_times.clear()
        self.hit_count = 0
        self.miss_count = 0
        self.logger.info("缓存已清除")

    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息

        Returns:
            Dict[str, Any]: 统计信息
        """
        total_requests = self.hit_count + self.miss_count
        hit_rate = (self.hit_count / total_requests * 100) if total_requests > 0 else 0

        return {
            'total_requests': total_requests,
            'hit_count': self.hit_count,
            'miss_count': self.miss_count,
            'hit_rate_percent': round(hit_rate, 2),
            'cache_size': len(self.cache),
            'max_size': self.max_size
        }


class CompatibilityEngine:
    """
    兼容性引擎
    
    负责检测角色配置的兼容性级别，并选择合适的处理器。
    """
    
    def __init__(self):
        """初始化兼容性引擎"""
        self.detector = CompatibilityDetector()
        self.handlers = {
            'legacy': LegacyHandler(),
            'simple': EnhancedHandler(),
            'advanced': AdvancedHandler(),
            'game': GameHandler()
        }
        self.logger = logging.getLogger(__name__)
    
    def detect_level(self, persona_config: Dict[str, Any]) -> str:
        """
        检测角色配置的兼容性级别
        
        Args:
            persona_config: 角色配置字典
            
        Returns:
            str: 兼容性级别 ('legacy', 'simple', 'advanced', 'game')
        """
        return self.detector.detect_compatibility_level(persona_config)
    
    def get_handler(self, level: str) -> BaseDialogueHandler:
        """
        根据兼容性级别获取对应的处理器
        
        Args:
            level: 兼容性级别
            
        Returns:
            BaseDialogueHandler: 对应的处理器实例
        """
        if level not in self.handlers:
            self.logger.warning(f"未知的兼容性级别: {level}，使用默认legacy处理器")
            return self.handlers['legacy']
        
        return self.handlers[level]
    
    def ensure_compatibility(self, persona_name: str, persona_config: Dict[str, Any]) -> bool:
        """
        确保角色配置的兼容性
        
        Args:
            persona_name: 角色名称
            persona_config: 角色配置
            
        Returns:
            bool: 是否兼容
        """
        try:
            level = self.detect_level(persona_config)
            handler = self.get_handler(level)
            return handler.validate_config(persona_config)
        except Exception as e:
            self.logger.error(f"角色 {persona_name} 兼容性检查失败: {e}")
            return False


class DynamicDialogueEngine:
    """
    动态对话引擎主类
    
    提供统一的接口来处理不同复杂度级别的角色对话增强。
    """
    
    def __init__(self, enable_cache: bool = True, cache_max_size: int = 1000, cache_ttl: int = 3600,
                 enable_error_handling: bool = True):
        """初始化动态对话引擎

        Args:
            enable_cache: 是否启用缓存
            cache_max_size: 缓存最大条目数
            cache_ttl: 缓存过期时间（秒）
            enable_error_handling: 是否启用错误处理
        """
        self.compatibility_engine = CompatibilityEngine()
        self.logger = logging.getLogger(__name__)

        # 错误处理机制
        self.enable_error_handling = enable_error_handling
        if enable_error_handling:
            self.error_handler = ErrorHandler()
        else:
            self.error_handler = None

        # 缓存机制
        self.enable_cache = enable_cache
        if enable_cache:
            self.dialogue_cache = CacheManager(max_size=cache_max_size, ttl_seconds=cache_ttl)
            self.config_cache = CacheManager(max_size=100, ttl_seconds=cache_ttl * 24)  # 配置缓存时间更长
            self.compatibility_cache = CacheManager(max_size=200, ttl_seconds=cache_ttl * 12)  # 兼容性检测缓存半天
        else:
            self.dialogue_cache = None
            self.config_cache = None
            self.compatibility_cache = None

        # 性能监控
        self.stats = {
            'total_requests': 0,
            'cache_hits': 0,
            'cache_misses': 0,
            'errors': 0,
            'total_processing_time': 0.0
        }

        self.logger.info(f"动态对话引擎初始化完成，缓存状态: {'启用' if enable_cache else '禁用'}, 错误处理: {'启用' if enable_error_handling else '禁用'}")
    
    def get_dialogue_examples(self, persona_name: str, attributes: Dict[str, Any] = None) -> str:
        """
        获取指定角色的对话示例（带缓存和错误处理机制）

        Args:
            persona_name: 角色名称
            attributes: 角色属性字典

        Returns:
            str: 格式化的对话示例文本
        """
        start_time = time.time()
        self.stats['total_requests'] += 1

        # 错误上下文
        error_context = {
            'operation': 'get_dialogue_examples',
            'persona_name': persona_name,
            'attributes': attributes
        }

        try:
            # 检查缓存（如果启用）
            if self.enable_cache and self.dialogue_cache:
                cache_key = f"dialogue:{persona_name}:{str(attributes or {})}"
                cached_result = self.dialogue_cache.get(cache_key)
                if cached_result is not None:
                    self.stats['cache_hits'] += 1
                    processing_time = time.time() - start_time
                    self.stats['total_processing_time'] += processing_time
                    self.logger.debug(f"对话示例缓存命中: {persona_name}, 用时: {processing_time:.3f}s")
                    return cached_result

            self.stats['cache_misses'] += 1

            # 导入角色配置（带错误处理）
            try:
                from config import PERSONAS
            except ImportError as e:
                if self.enable_error_handling and self.error_handler:
                    self.error_handler.log_error(e, error_context, ErrorSeverity.HIGH)
                    self.error_handler.set_fallback_mode(FallbackMode.DEGRADED, "无法导入角色配置")
                self.logger.error(f"无法导入角色配置: {e}")
                return ""

            if persona_name not in PERSONAS:
                error_msg = f"角色 {persona_name} 不存在"
                if self.enable_error_handling and self.error_handler:
                    self.error_handler.log_error(
                        ValueError(error_msg),
                        error_context,
                        ErrorSeverity.MEDIUM
                    )
                self.logger.error(error_msg)
                return ""

            persona_config = PERSONAS[persona_name]

            # 检测兼容性级别（带缓存和错误处理）
            level = None
            if self.enable_cache and self.compatibility_cache:
                try:
                    config_hash = hashlib.md5(str(persona_config).encode()).hexdigest()
                    compat_cache_key = f"compatibility:{persona_name}:{config_hash}"
                    level = self.compatibility_cache.get(compat_cache_key)
                    if level is None:
                        level = self.compatibility_engine.detect_level(persona_config)
                        self.compatibility_cache.put(compat_cache_key, level)
                except Exception as e:
                    if self.enable_error_handling and self.error_handler:
                        self.error_handler.log_error(e, error_context, ErrorSeverity.LOW)
                    level = self.compatibility_engine.detect_level(persona_config)
            else:
                level = self.compatibility_engine.detect_level(persona_config)

            # 获取处理器（带降级处理）
            handler = None
            try:
                handler = self.compatibility_engine.get_handler(level)
            except Exception as e:
                if self.enable_error_handling and self.error_handler:
                    self.error_handler.log_error(e, error_context, ErrorSeverity.HIGH)
                    self.error_handler.set_fallback_mode(FallbackMode.LEGACY, f"处理器获取失败: {e}")
                # 降级到传统处理器
                handler = self.compatibility_engine.get_handler('legacy')

            # 获取对话示例（带重试机制）
            dialogue_examples = ""
            max_retries = 2 if self.enable_error_handling else 0

            for attempt in range(max_retries + 1):
                try:
                    dialogue_examples = handler.get_dialogue_examples(persona_config, attributes or {})
                    break  # 成功则退出重试循环

                except Exception as e:
                    if self.enable_error_handling and self.error_handler:
                        severity = ErrorSeverity.HIGH if attempt == max_retries else ErrorSeverity.MEDIUM
                        self.error_handler.log_error(e, {**error_context, 'attempt': attempt + 1}, severity)

                    if attempt < max_retries:
                        self.logger.warning(f"获取对话示例失败，重试中... (尝试 {attempt + 1}/{max_retries + 1})")
                        time.sleep(0.1)  # 短暂延迟后重试
                    else:
                        # 最后一次尝试失败，降级处理
                        if self.enable_error_handling and self.error_handler:
                            self.error_handler.set_fallback_mode(FallbackMode.LEGACY, f"对话示例生成失败: {e}")
                        self.logger.error(f"获取对话示例最终失败: {e}")
                        dialogue_examples = ""

            # 缓存结果（如果启用且有结果）
            if self.enable_cache and self.dialogue_cache and dialogue_examples:
                try:
                    cache_key = f"dialogue:{persona_name}:{str(attributes or {})}"
                    self.dialogue_cache.put(cache_key, dialogue_examples)
                except Exception as e:
                    if self.enable_error_handling and self.error_handler:
                        self.error_handler.log_error(e, error_context, ErrorSeverity.LOW)

            processing_time = time.time() - start_time
            self.stats['total_processing_time'] += processing_time
            self.logger.debug(f"对话示例生成完成: {persona_name}, 用时: {processing_time:.3f}s")

            return dialogue_examples

        except Exception as e:
            self.stats['errors'] += 1
            processing_time = time.time() - start_time
            self.stats['total_processing_time'] += processing_time

            if self.enable_error_handling and self.error_handler:
                self.error_handler.log_error(e, error_context, ErrorSeverity.HIGH)

            self.logger.error(f"获取角色 {persona_name} 对话示例失败: {e}")
            return ""
    
    def update_attributes(self, persona_name: str, attribute_changes: Dict[str, Any]) -> bool:
        """
        更新角色属性
        
        Args:
            persona_name: 角色名称
            attribute_changes: 属性变化字典
            
        Returns:
            bool: 是否更新成功
        """
        try:
            # 这里可以添加属性更新逻辑
            # 目前主要是预留接口，实际更新在记忆管理中处理
            self.logger.info(f"角色 {persona_name} 属性更新: {attribute_changes}")
            return True
        except Exception as e:
            self.logger.error(f"更新角色 {persona_name} 属性失败: {e}")
            return False
    
    def get_current_state(self, persona_name: str) -> Dict[str, Any]:
        """
        获取角色当前状态
        
        Args:
            persona_name: 角色名称
            
        Returns:
            Dict[str, Any]: 角色状态信息
        """
        try:
            from config import PERSONAS
            
            if persona_name not in PERSONAS:
                return {}
            
            persona_config = PERSONAS[persona_name]
            
            # 检测兼容性级别
            level = self.compatibility_engine.detect_level(persona_config)
            handler = self.compatibility_engine.get_handler(level)
            
            # 获取当前状态
            current_state = handler.get_current_state(persona_config)
            
            return {
                'persona_name': persona_name,
                'compatibility_level': level,
                'state': current_state
            }
            
        except Exception as e:
            self.logger.error(f"获取角色 {persona_name} 当前状态失败: {e}")
            return {}
    
    def inject_dialogue_to_prompt(self, base_prompt: str, persona_name: str, attributes: Dict[str, Any] = None) -> str:
        """
        将动态对话示例注入到基础提示词中
        
        Args:
            base_prompt: 基础提示词
            persona_name: 角色名称
            attributes: 角色属性字典
            
        Returns:
            str: 增强后的提示词
        """
        try:
            # 获取对话示例
            dialogue_examples = self.get_dialogue_examples(persona_name, attributes)
            
            if not dialogue_examples:
                # 如果没有对话示例，返回原始提示词
                return base_prompt
            
            # 注入对话示例到提示词末尾
            enhanced_prompt = base_prompt + "\n\n" + dialogue_examples
            
            self.logger.debug(f"为角色 {persona_name} 注入对话示例，长度: {len(dialogue_examples)}")
            
            return enhanced_prompt
            
        except Exception as e:
            self.logger.error(f"为角色 {persona_name} 注入对话示例失败: {e}")
            return base_prompt
    
    def get_supported_levels(self) -> List[str]:
        """
        获取支持的兼容性级别列表
        
        Returns:
            List[str]: 支持的级别列表
        """
        return list(self.compatibility_engine.handlers.keys())
    
    def validate_persona_config(self, persona_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        验证角色配置
        
        Args:
            persona_config: 角色配置
            
        Returns:
            Dict[str, Any]: 验证结果
        """
        try:
            level = self.compatibility_engine.detect_level(persona_config)
            handler = self.compatibility_engine.get_handler(level)
            
            validation_result = handler.validate_config(persona_config)
            
            return {
                'level': level,
                'valid': validation_result,
                'handler_type': type(handler).__name__
            }
            
        except Exception as e:
            return {
                'level': 'unknown',
                'valid': False,
                'error': str(e)
            }
    
    def clear_cache(self):
        """清除所有缓存"""
        if self.enable_cache:
            if self.dialogue_cache:
                self.dialogue_cache.clear()
            if self.config_cache:
                self.config_cache.clear()
            if self.compatibility_cache:
                self.compatibility_cache.clear()

        # 重置旧的缓存引用（向后兼容）
        if hasattr(self, '_handler_cache'):
            self._handler_cache.clear()
        if hasattr(self, '_dialogue_cache'):
            self._dialogue_cache.clear()

        self.logger.info("动态对话引擎缓存已清除")

    def get_cache_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息

        Returns:
            Dict[str, Any]: 综合统计信息
        """
        if not self.enable_cache:
            return {'cache_enabled': False}

        total_requests = self.stats['total_requests']
        cache_hit_rate = (self.stats['cache_hits'] / total_requests * 100) if total_requests > 0 else 0
        avg_processing_time = (self.stats['total_processing_time'] / total_requests) if total_requests > 0 else 0

        result = {
            'cache_enabled': True,
            'engine_stats': {
                'total_requests': total_requests,
                'cache_hits': self.stats['cache_hits'],
                'cache_misses': self.stats['cache_misses'],
                'errors': self.stats['errors'],
                'cache_hit_rate_percent': round(cache_hit_rate, 2),
                'avg_processing_time_ms': round(avg_processing_time * 1000, 2),
                'total_processing_time_seconds': round(self.stats['total_processing_time'], 3)
            }
        }

        # 添加各缓存管理器的统计
        if self.dialogue_cache:
            result['dialogue_cache'] = self.dialogue_cache.get_stats()
        if self.config_cache:
            result['config_cache'] = self.config_cache.get_stats()
        if self.compatibility_cache:
            result['compatibility_cache'] = self.compatibility_cache.get_stats()

        return result

    def preload_cache(self, persona_names: List[str] = None):
        """预热缓存

        Args:
            persona_names: 要预热的角色名称列表，如果为None则预热所有角色
        """
        if not self.enable_cache:
            self.logger.info("缓存已禁用，跳过预热")
            return

        try:
            from config import PERSONAS

            if persona_names is None:
                persona_names = list(PERSONAS.keys())

            self.logger.info(f"开始预热缓存，角色数量: {len(persona_names)}")

            for persona_name in persona_names:
                if persona_name in PERSONAS:
                    # 预热对话示例缓存（无属性）
                    self.get_dialogue_examples(persona_name, None)

                    # 预热兼容性检测缓存
                    persona_config = PERSONAS[persona_name]
                    config_hash = hashlib.md5(str(persona_config).encode()).hexdigest()
                    compat_cache_key = f"compatibility:{persona_name}:{config_hash}"
                    if self.compatibility_cache:
                        level = self.compatibility_engine.detect_level(persona_config)
                        self.compatibility_cache.put(compat_cache_key, level)

            self.logger.info(f"缓存预热完成，已处理角色: {len(persona_names)}")

        except Exception as e:
            self.logger.error(f"缓存预热失败: {e}")

    def get_performance_report(self) -> str:
        """生成性能报告

        Returns:
            str: 格式化的性能报告
        """
        stats = self.get_cache_stats()

        if not stats.get('cache_enabled', False):
            return "缓存已禁用，无性能数据"

        report_lines = [
            "=== 动态对话引擎性能报告 ===",
            "",
            "引擎统计:"            f"  总请求数: {stats['engine_stats']['total_requests']}",
            f"  缓存命中: {stats['engine_stats']['cache_hits']}",
            f"  缓存未命中: {stats['engine_stats']['cache_misses']}",
            f"  错误次数: {stats['engine_stats']['errors']}",
            f"  缓存命中率: {stats['engine_stats']['cache_hit_rate_percent']}%",
            f"  平均处理时间: {stats['engine_stats']['avg_processing_time_ms']}ms",
            f"  总处理时间: {stats['engine_stats']['total_processing_time_seconds']}s",
        ]

        # 添加各缓存的详细统计
        for cache_name in ['dialogue_cache', 'config_cache', 'compatibility_cache']:
            if cache_name in stats:
                cache_stats = stats[cache_name]
                report_lines.extend([
                    "",
                    f"{cache_name} 统计:"                    f"  缓存大小: {cache_stats['cache_size']}/{cache_stats['max_size']}",
                    f"  命中率: {cache_stats['hit_rate_percent']}%",
                    f"  总请求: {cache_stats['total_requests']}"
                ])

        return "\n".join(report_lines)

    def get_error_summary(self) -> Dict[str, Any]:
        """获取错误摘要

        Returns:
            Dict[str, Any]: 错误统计信息
        """
        if not self.enable_error_handling or not self.error_handler:
            return {'error_handling_enabled': False}

        return self.error_handler.get_error_summary()

    def get_system_health(self) -> Dict[str, Any]:
        """获取系统健康状态

        Returns:
            Dict[str, Any]: 系统健康信息
        """
        health_info = {
            'status': 'healthy',
            'timestamp': time.time(),
            'components': {}
        }

        # 检查缓存状态
        if self.enable_cache:
            cache_stats = self.get_cache_stats()
            if cache_stats.get('cache_enabled', False):
                total_cache_requests = sum([
                    cache_stats.get('dialogue_cache', {}).get('total_requests', 0),
                    cache_stats.get('config_cache', {}).get('total_requests', 0),
                    cache_stats.get('compatibility_cache', {}).get('total_requests', 0)
                ])
                health_info['components']['cache'] = {
                    'status': 'healthy' if total_cache_requests > 0 else 'idle',
                    'total_requests': total_cache_requests
                }
            else:
                health_info['components']['cache'] = {'status': 'disabled'}
        else:
            health_info['components']['cache'] = {'status': 'disabled'}

        # 检查错误处理状态
        if self.enable_error_handling and self.error_handler:
            error_summary = self.error_handler.get_error_summary()
            error_count = error_summary.get('total_errors', 0)
            fallback_mode = error_summary.get('fallback_mode', 'NORMAL')

            if error_count > 100:
                health_info['status'] = 'degraded'
                health_info['components']['error_handling'] = {
                    'status': 'warning',
                    'error_count': error_count,
                    'fallback_mode': fallback_mode
                }
            elif fallback_mode != 'NORMAL':
                health_info['status'] = 'degraded'
                health_info['components']['error_handling'] = {
                    'status': 'degraded',
                    'fallback_mode': fallback_mode
                }
            else:
                health_info['components']['error_handling'] = {
                    'status': 'healthy',
                    'error_count': error_count,
                    'fallback_mode': fallback_mode
                }
        else:
            health_info['components']['error_handling'] = {'status': 'disabled'}

        # 检查兼容性引擎状态
        try:
            supported_levels = self.get_supported_levels()
            health_info['components']['compatibility_engine'] = {
                'status': 'healthy',
                'supported_levels': supported_levels,
                'handler_count': len(supported_levels)
            }
        except Exception as e:
            health_info['status'] = 'unhealthy'
            health_info['components']['compatibility_engine'] = {
                'status': 'error',
                'error': str(e)
            }

        return health_info

    def get_comprehensive_report(self) -> str:
        """生成综合系统报告

        Returns:
            str: 格式化的综合报告
        """
        report_lines = [
            "=== 动态对话引擎综合报告 ===",
            f"生成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            ""
        ]

        # 系统健康状态
        health = self.get_system_health()
        report_lines.extend([
            "系统状态:",
            f"  整体状态: {health['status']}",
            f"  组件数量: {len(health['components'])}",
            ""
        ])

        # 组件状态详情
        for component_name, component_info in health['components'].items():
            status = component_info['status']
            report_lines.append(f"{component_name}:")
            report_lines.append(f"  状态: {status}")

            if component_name == 'cache' and status != 'disabled':
                cache_stats = self.get_cache_stats()
                if cache_stats.get('cache_enabled'):
                    report_lines.append(f"  缓存命中率: {cache_stats['engine_stats']['cache_hit_rate_percent']}%")
                    report_lines.append(f"  平均响应时间: {cache_stats['engine_stats']['avg_processing_time_ms']}ms")

            elif component_name == 'error_handling' and status != 'disabled':
                error_summary = self.get_error_summary()
                if error_summary.get('error_handling_enabled'):
                    report_lines.append(f"  错误总数: {error_summary['total_errors']}")
                    report_lines.append(f"  当前模式: {error_summary['fallback_mode']}")

            elif component_name == 'compatibility_engine':
                if 'supported_levels' in component_info:
                    report_lines.append(f"  支持级别: {', '.join(component_info['supported_levels'])}")
                    report_lines.append(f"  处理器数量: {component_info['handler_count']}")

            report_lines.append("")

        # 性能统计
        if self.enable_cache:
            cache_stats = self.get_cache_stats()
            if cache_stats.get('cache_enabled'):
                report_lines.extend([
                    "性能统计:",
                    f"  总请求数: {cache_stats['engine_stats']['total_requests']}",
                    f"  缓存命中率: {cache_stats['engine_stats']['cache_hit_rate_percent']}%",
                    f"  平均处理时间: {cache_stats['engine_stats']['avg_processing_time_ms']}ms",
                    f"  错误率: {(cache_stats['engine_stats']['errors'] / max(cache_stats['engine_stats']['total_requests'], 1) * 100):.2f}%",
                    ""
                ])

        # 错误摘要（如果启用）
        if self.enable_error_handling and self.error_handler:
            error_summary = self.error_handler.get_error_summary()
            if error_summary.get('error_handling_enabled', False) and error_summary['total_errors'] > 0:
                report_lines.extend([
                    "错误摘要:",
                    f"  总错误数: {error_summary['total_errors']}",
                    f"  当前降级模式: {error_summary['fallback_mode']}",
                    ""
                ])

                # 显示最近错误
                if error_summary['recent_errors']:
                    report_lines.append("最近错误:")
                    for error in error_summary['recent_errors'][:5]:  # 只显示最近5个
                        error_time = time.strftime('%H:%M:%S', time.localtime(error['timestamp']))
                        report_lines.append(f"  [{error_time}] {error['error_type']}: {error['message']}")
                    report_lines.append("")

        return "\n".join(report_lines)

    def reset_stats(self):
        """重置统计信息"""
        self.stats = {
            'total_requests': 0,
            'cache_hits': 0,
            'cache_misses': 0,
            'errors': 0,
            'total_processing_time': 0.0
        }

        # 重置缓存统计
        if self.enable_cache:
            if self.dialogue_cache:
                self.dialogue_cache.hit_count = 0
                self.dialogue_cache.miss_count = 0
            if self.config_cache:
                self.config_cache.hit_count = 0
                self.config_cache.miss_count = 0
            if self.compatibility_cache:
                self.compatibility_cache.hit_count = 0
                self.compatibility_cache.miss_count = 0

        # 重置错误日志
        if self.enable_error_handling and self.error_handler:
            self.error_handler.error_log.clear()
            self.error_handler.fallback_mode = FallbackMode.NORMAL

        self.logger.info("统计信息已重置")
