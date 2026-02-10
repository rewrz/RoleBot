#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
测试动态对话模块

验证模块化动态对话系统的功能。
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_module_imports():
    """测试模块导入"""
    print("=== 测试模块导入 ===")

    try:
        from dynamic_dialogue import create_engine, get_dialogue_examples, inject_dialogue_to_prompt
        print("✅ 主模块导入成功")
    except Exception as e:
        print(f"❌ 主模块导入失败: {e}")
        return False

    try:
        from dynamic_dialogue.core.engine import DynamicDialogueEngine, CompatibilityEngine
        print("✅ 核心引擎导入成功")
    except Exception as e:
        print(f"❌ 核心引擎导入失败: {e}")
        return False

    try:
        from dynamic_dialogue.core.handlers import (
            BaseDialogueHandler, LegacyHandler, EnhancedHandler, AdvancedHandler, GameHandler
        )
        print("✅ 处理器导入成功")
    except Exception as e:
        print(f"❌ 处理器导入失败: {e}")
        return False

    try:
        from dynamic_dialogue.utils.compatibility_utils import CompatibilityDetector, ConfigMigrator
        from dynamic_dialogue.utils.attribute_utils import AttributeValidator, AttributeCalculator
        from dynamic_dialogue.utils.dialogue_utils import DialogueMatcher, DialogueFormatter
        print("✅ 工具模块导入成功")
    except Exception as e:
        print(f"❌ 工具模块导入失败: {e}")
        return False

    try:
        from dynamic_dialogue.config.templates import (
            get_legacy_template, get_simple_template, get_advanced_template, get_game_template
        )
        print("✅ 配置模板导入成功")
    except Exception as e:
        print(f"❌ 配置模板导入失败: {e}")
        return False

    return True

def test_engine_creation():
    """测试引擎创建"""
    print("\n=== 测试引擎创建 ===")

    try:
        from dynamic_dialogue import create_engine

        engine = create_engine()
        print(f"✅ 引擎创建成功: {type(engine).__name__}")

        # 测试基本方法
        supported_levels = engine.get_supported_levels()
        print(f"✅ 支持的兼容性级别: {supported_levels}")

        return True
    except Exception as e:
        print(f"❌ 引擎创建失败: {e}")
        return False

def test_compatibility_detection():
    """测试兼容性检测"""
    print("\n=== 测试兼容性检测 ===")

    try:
        from dynamic_dialogue.core.engine import CompatibilityEngine
        from config import PERSONAS

        engine = CompatibilityEngine()

        # 测试不同角色的兼容性检测
        test_personas = ["Makise Kurisu", "Kato Megumi", "Itsuka Kotori", "AIgirl", "AyaseAmu", "GJian"]

        for persona_name in test_personas:
            if persona_name in PERSONAS:
                persona_config = PERSONAS[persona_name]
                level = engine.detect_level(persona_config)
                handler = engine.get_handler(level)

                print(f"✅ {persona_name}: 级别={level}, 处理器={type(handler).__name__}")

                # 测试配置验证
                is_valid = handler.validate_config(persona_config)
                print(f"   配置验证: {'通过' if is_valid else '失败'}")

                # 测试状态获取
                state = handler.get_current_state(persona_config)
                print(f"   状态: {state.get('status', '未知')}")
            else:
                print(f"⚠️ 角色 {persona_name} 不存在")

        return True
    except Exception as e:
        print(f"❌ 兼容性检测失败: {e}")
        return False

def test_dialogue_examples():
    """测试对话示例生成"""
    print("\n=== 测试对话示例生成 ===")

    try:
        from dynamic_dialogue import create_engine
        from config import PERSONAS

        engine = create_engine()

        # 测试有对话矩阵的角色
        test_personas = ["AyaseAmu", "AIgirl"]

        for persona_name in test_personas:
            if persona_name in PERSONAS:
                print(f"\n📖 测试角色: {persona_name}")

                # 获取对话示例
                examples = engine.get_dialogue_examples(persona_name)

                if examples:
                    print("✅ 对话示例生成成功:")
                    print(examples[:200] + "..." if len(examples) > 200 else examples)
                else:
                    print("⚠️ 无对话示例（可能是传统角色）")

                # 测试提示词注入
                base_prompt = f"你是{persona_name}。"
                enhanced_prompt = engine.inject_dialogue_to_prompt(base_prompt, persona_name)

                if enhanced_prompt != base_prompt:
                    print("✅ 提示词注入成功")
                    print(f"   原始长度: {len(base_prompt)}")
                    print(f"   增强后长度: {len(enhanced_prompt)}")
                else:
                    print("⚠️ 提示词未被增强")

        return True
    except Exception as e: # noqa: E722
        print(f"❌ 对话示例生成失败: {e}")
        return False

def test_attribute_system():
    """测试属性系统"""
    print("\n=== 测试属性系统 ===")

    try:
        from dynamic_dialogue.utils.attribute_utils import AttributeValidator, AttributeCalculator
        from config import PERSONAS

        validator = AttributeValidator()
        calculator = AttributeCalculator()

        # 测试绫濑亚梦的属性
        if "AyaseAmu" in PERSONAS:
            ayase_config = PERSONAS["AyaseAmu"]
            dynamic_attributes = ayase_config.get("dynamic_attributes", {})

            print("📊 测试绫濑亚梦的属性:")

            for attr_name, attr_config in dynamic_attributes.items():
                print(f"  属性: {attr_name}")
                print(f"    配置验证: {'通过' if validator.validate_attribute_config(attr_name, attr_config) else '失败'}")

                # 测试属性计算
                initial_value = attr_config.get("initial_value", 0)
                new_value = calculator.calculate_attribute_change(initial_value, 10, attr_config)
                print(f"    初始值: {initial_value}, 增加10后: {new_value}")

        return True
    except Exception as e: # noqa: E722
        print(f"❌ 属性系统测试失败: {e}")
        return False

def test_config_templates():
    """测试配置模板"""
    print("\n=== 测试配置模板 ===")

    try:
        from dynamic_dialogue.config.templates import (
            get_legacy_template, get_simple_template, get_advanced_template, get_game_template,
            get_template_by_level, validate_template
        )

        # 测试不同级别的模板
        levels = ['legacy', 'simple', 'advanced', 'game']

        for level in levels:
            template = get_template_by_level(level)
            is_valid = validate_template(template, level)

            print(f"✅ {level} 模板: {'有效' if is_valid else '无效'}")

            # 显示模板的基本信息
            if 'prompt' in template:
                prompt_preview = template['prompt'][:50] + "..." if len(template['prompt']) > 50 else template['prompt']
                print(f"   提示词: {prompt_preview}")

            if 'dynamic_attributes' in template:
                attr_count = len(template['dynamic_attributes'])
                print(f"   属性数量: {attr_count}")

            if 'dialogue_matrix' in template:
                matrix_count = len(template['dialogue_matrix'])
                print(f"   对话矩阵状态数: {matrix_count}")

        return True
    except Exception as e: # noqa: E722
        print(f"❌ 配置模板测试失败: {e}")
        return False

def test_integration():
    """测试集成效果"""
    print("\n=== 测试集成效果 ===")

    try:
        from dynamic_dialogue import inject_dialogue_to_prompt
        from config import PERSONAS

        # 测试绫濑亚梦的完整流程
        if "AyaseAmu" in PERSONAS:
            base_prompt = PERSONAS["AyaseAmu"]["prompt"]
            enhanced_prompt = inject_dialogue_to_prompt(base_prompt, "AyaseAmu")

            print("🔄 绫濑亚梦集成测试:")
            print(f"   原始提示词长度: {len(base_prompt)}")
            print(f"   增强后提示词长度: {len(enhanced_prompt)}")
            print(f"   增加长度: {len(enhanced_prompt) - len(base_prompt)}")

            # 检查是否包含对话示例
            has_examples = "动态对话示例" in enhanced_prompt
            print(f"   包含对话示例: {'是' if has_examples else '否'}")

        # 测试君子贱的兼容性
        if "GJian" in PERSONAS:
            base_prompt = PERSONAS["GJian"]["prompt"]
            enhanced_prompt = inject_dialogue_to_prompt(base_prompt, "GJian")

            print("🔄 君子贱兼容性测试:")
            print(f"   原始提示词长度: {len(base_prompt)}")
            print(f"   增强后提示词长度: {len(enhanced_prompt)}")
            print(f"   是否保持不变: {'是' if enhanced_prompt == base_prompt else '否'}")

        return True
    except Exception as e: # noqa: E722
        print(f"❌ 集成测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("🚀 开始测试动态对话模块")
    print("=" * 60)

    tests = [
        test_module_imports,
        test_engine_creation,
        test_compatibility_detection,
        test_dialogue_examples,
        test_attribute_system,
        test_config_templates,
        test_integration
    ]

    passed = 0
    total = len(tests)

    for test in tests:
        try:
            if test():
                passed += 1
            else:
                print(f"⚠️  {test.__name__} 未完全通过")
        except Exception as e:
            print(f"❌ {test.__name__} 异常: {e}")

    print("\n" + "=" * 60)
    print(f"📊 测试结果: {passed}/{total} 通过")

    if passed == total:
        print("🎉 所有测试通过！模块工作正常。")
        return True
    else:
        print("⚠️ 部分测试失败，请检查模块实现。")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
