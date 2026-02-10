# 测试套件文档

## 📋 概述

本项目采用结构化的测试组织方式，将原本散布在根目录的测试文件重新组织到统一的测试目录结构中，提高了测试的可维护性和可读性。

## 📁 目录结构

```
tests/
├── __init__.py                    # 测试包初始化文件
├── conftest.py                   # 共享测试配置和fixtures
├── README.md                     # 测试文档
├── run_all_tests.py              # 统一测试运行器
├── unit/                         # 单元测试
│   └── test_holiday_manager.py   # 节日管理器单元测试
├── integration/                  # 集成测试
│   └── test_holiday_integration.py   # 节日功能集成测试
├── functional/                   # 功能测试
│   ├── test_image_generation.py      # 图片生成功能测试
│   ├── test_reasoning_management.py  # 推理管理功能测试
│   └── test_robustness.py           # 健壮性功能测试
├── tools/                        # 工具测试
│   ├── test_weather_tool.py          # 天气工具测试
│   └── test_almanac_tool.py          # 黄历工具测试
└── utils/                        # 测试工具和辅助函数（预留）
```

## 🏗️ 测试分类说明

### 单元测试 (Unit Tests)
- **位置**: `tests/unit/`
- **目的**: 测试单个模块或函数的正确性
- **特点**: 隔离性强，通常使用mock和stub
- **示例**: `test_holiday_manager.py` - 测试节日管理器的核心功能

### 集成测试 (Integration Tests)
- **位置**: `tests/integration/`
- **目的**: 测试多个模块之间的交互和协作
- **特点**: 关注模块间的接口和数据流
- **示例**: `test_holiday_integration.py` - 测试节日功能的整体集成

### 功能测试 (Functional Tests)
- **位置**: `tests/functional/`
- **目的**: 测试完整功能的正确性和稳定性
- **特点**: 端到端的测试，更接近用户使用场景
- **示例**:
  - `test_image_generation.py` - 测试图片生成功能
  - `test_reasoning_management.py` - 测试推理管理功能
  - `test_robustness.py` - 测试系统健壮性

### 工具测试 (Tools Tests)
- **位置**: `tests/tools/`
- **目的**: 测试外部工具和服务的集成
- **特点**: 通常涉及网络请求和外部依赖
- **示例**:
  - `test_weather_tool.py` - 测试天气查询功能
  - `test_almanac_tool.py` - 测试黄历查询功能

## 🚀 运行测试

### 运行所有测试
```bash
cd tests
python run_all_tests.py
```

### 运行特定类别的测试
```bash
# 运行单元测试
python -m unittest tests.unit.test_holiday_manager

# 运行集成测试
python -m unittest tests.integration.test_holiday_integration

# 运行功能测试
python -m unittest tests.functional.test_image_generation
```

### 运行单个测试文件
```bash
# 直接运行测试文件
python tests/unit/test_holiday_manager.py
python tests/functional/test_robustness.py
```

## ⚙️ 共享配置

### Fixtures
`conftest.py` 提供了共享的测试fixtures：

- `temp_dir`: 临时目录
- `temp_file`: 临时文件
- `sample_user_data`: 示例用户数据
- `mock_message`: 模拟XMPP消息
- `mock_chatbot`: 模拟聊天机器人
- `sample_holiday_config`: 示例节日配置
- `sample_persona_metadata`: 示例角色卡元数据

### 辅助函数
- `create_test_holiday_file()`: 创建测试节日文件
- `load_test_holiday_file()`: 加载测试节日文件
- `TestDataGenerator`: 测试数据生成器类

## 📝 测试规范

### 命名规范
- 测试文件: `test_<功能模块>.py`
- 测试类: `Test<功能模块>`
- 测试方法: `test_<具体功能>`

### 代码规范
- 使用中文注释和文档字符串
- 遵循unittest框架的最佳实践
- 适当使用fixtures和辅助函数
- 保持测试的独立性和可重复性

### 错误处理
- 网络相关的测试应该考虑连接失败的情况
- 对于外部依赖，适当使用mock和skip装饰器
- 记录详细的错误信息便于调试

## 🔄 迁移说明

### 原测试文件映射
- `test_user_holiday_manager.py` → `tests/unit/test_holiday_manager.py`
- `test_holiday_commands.py` → 合并到 `tests/unit/test_holiday_manager.py`
- `test_holiday_templates.py` → `tests/integration/test_holiday_integration.py`
- `test_user_holiday_integration.py` → `tests/integration/test_holiday_integration.py`
- `test_reminder_templates.py` → `tests/integration/test_holiday_integration.py`
- `test_tool.py` → 分拆到 `tests/tools/` 和 `tests/functional/`
- `test_image_generation.py` → `tests/functional/test_image_generation.py`
- `test_reasoning_management.py` → `tests/functional/test_reasoning_management.py`
- `test_robustness.py` → `tests/functional/test_robustness.py`

### 清理计划
重组完成后，将逐步删除根目录下的旧测试文件：
1. 删除重复和冗余的测试文件
2. 更新相关文档和引用
3. 验证所有功能仍正常工作

## 🎯 优势

1. **结构清晰**: 测试按功能分类，一目了然
2. **减少重复**: 合并相似功能的测试，消除冗余代码
3. **易于维护**: 统一的测试框架和命名规范
4. **便于扩展**: 新增测试时有明确的分类指引
5. **提高效率**: 共享的测试配置和辅助工具

## 📞 支持

如有问题或建议，请联系开发团队或提交Issue。
