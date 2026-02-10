#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
动态对话系统核心模块

包含核心引擎、处理器和状态机等核心组件。
"""

from .engine import DynamicDialogueEngine, CompatibilityEngine
from .handlers import (
    BaseDialogueHandler,
    LegacyHandler,
    EnhancedHandler,
    AdvancedHandler,
    GameHandler
)
from .state_machine import AttributeStateEngine

__all__ = [
    'DynamicDialogueEngine',
    'CompatibilityEngine',
    'BaseDialogueHandler',
    'LegacyHandler',
    'EnhancedHandler',
    'AdvancedHandler',
    'GameHandler',
    'AttributeStateEngine'
]
