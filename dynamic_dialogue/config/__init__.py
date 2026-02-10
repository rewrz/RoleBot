#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
动态对话系统配置模块

包含配置模板、默认设置和配置验证等功能。
"""

from .templates import (
    get_legacy_template,
    get_simple_template,
    get_advanced_template,
    get_game_template
)

__all__ = [
    'get_legacy_template',
    'get_simple_template',
    'get_advanced_template',
    'get_game_template'
]
