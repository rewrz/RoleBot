# XMPP AI机器人使用指南

## 功能概述

XMPP AI机器人现已全面升级，支持：

- ✅ **多API支持**：同时配置多个OpenAI API，自动切换防失效
- ✅ **多工作流支持**：同时配置多个不同的Dify工作流
- ✅ **异步执行**：长时间运行的任务在后台执行，不阻塞机器人响应
- ✅ **参数覆盖**：运行时支持动态覆盖默认参数
- ✅ **灵活配置**：无需修改代码，只需在配置文件中添加新工作流
- ✅ **健壮处理**：完善的错误处理和自动恢复机制
- ✅ **记忆总结**：智能对话记忆管理和自动总结
- ✅ **健康监控**：实时系统状态监控和自动维护
- ✅ **群聊支持**：支持在群聊中使用所有功能，只需@机器人即可触发

## 🚀 快速开始

### 1. 查看可用指令
```
/help
```

### 2. 列出所有工作流
```
/dify list
```

### 3. 执行工作流
```
/dify 每日热点
```

## 配置说明

### 1. 多API配置（防失效保护）

在 `config.py` 中配置多个OpenAI API，系统会自动切换到可用的API：

```python
OPENAI_API_CONFIGS = [
    {
        "name": "primary",  # API名称
        "api_key": "sk-your-primary-key",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4",
        "weight": 10,  # 优先级权重，数字越大优先级越高
        "enabled": True
    },
    {
        "name": "backup",
        "api_key": "sk-your-backup-key",
        "base_url": "https://your-backup-api.com/v1",
        "model": "gpt-3.5-turbo",
        "weight": 5,
        "enabled": True
    }
]

# 默认使用的API（设为None表示自动选择）
DEFAULT_OPENAI_API_NAME = None

# API健康检查配置
API_HEALTH_CHECK_INTERVAL = 300  # 检查间隔（秒）
API_FAILURE_THRESHOLD = 3        # 失败阈值
API_RECOVERY_THRESHOLD = 1        # 恢复阈值
```

#### API配置说明：
- **多API支持**：配置多个API，防止单点失效
- **自动切换**：当API失败达到阈值时自动切换到其他可用API
- **优先级权重**：权重高的API优先使用
- **健康检查**：定期检查所有API的可用性

#### API管理指令：
```
/api status          # 查看所有API状态
/api switch primary  # 手动切换到指定API
```

### 2. 在 `config.py` 中配置工作流

```python
DIFY_WORKFLOWS = {
    "每日热点": {
        "api_url": "http://192.168.1.2/v1/chat-messages",
        "api_key": "app-xxxxx",
        "default_inputs": {
            "url": "https://hotapi.gal.moe/all",
            "result_num": 5
        },
        "description": "获取每日热点新闻"
    },
    "新闻摘要": {
        "api_url": "http://your-dify-server/v1/chat-messages",
        "api_key": "app-your-news-key",
        "default_inputs": {
            "source": "news_api",
            "max_length": 1000,
            "language": "zh-CN"
        },
        "description": "生成新闻摘要"
    },
    "文本翻译": {
        "api_url": "http://your-dify-server/v1/chat-messages",
        "api_key": "app-your-translate-key",
        "default_inputs": {
            "target_language": "en",
            "source_language": "zh"
        },
        "description": "多语言文本翻译"
    }
}
```

### 2. 工作流配置详解

每个工作流配置包含以下字段：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `api_url` | string | 是 | Dify API服务器地址 |
| `api_key` | string | 是 | 认证密钥（Bearer Token） |
| `default_inputs` | object | 是 | 默认输入参数字典 |
| `description` | string | 否 | 工作流描述说明 |

#### 支持的参数类型：
- **字符串**：`"key": "value"`
- **整数**：`"key": 123`
- **浮点数**：`"key": 3.14`
- **布尔值**：`"key": true`
- **数组**：`"key": ["item1", "item2"]`
- **对象**：`"key": {"nested": "value"}`

## 详细使用方法

### 1. 指令格式说明

#### 列出工作流
```
/dify list
```
显示所有已配置的工作流及其描述。

#### 执行工作流
```
# 基础用法
/dify <工作流名称>

# 带参数覆盖
/dify <工作流名称> [参数1=值1] [参数2=值2] ...

# 带用户查询（推荐）
/dify <工作流名称> [参数覆盖] [用户查询内容]
```

- **工作流名称**：必填，必须与配置中的键名完全匹配
- **参数覆盖**：可选，使用 `key=value` 格式覆盖默认参数
- **用户查询**：可选，传递给Dify工作流的实际查询内容

### 2. 参数类型支持

| 类型 | 示例 | 说明 |
|------|------|------|
| 字符串 | `name=张三` | 文本参数 |
| 整数 | `count=10` | 整数参数 |
| 浮点数 | `score=3.14` | 小数参数 |
| 布尔值 | `enable=true` | 布尔参数 |

### 3. 异步执行流程

```
用户发送指令 → 机器人立即确认 → 后台执行工作流 → 执行完成推送结果
     ↑              ↑                    ↑              ↑
   即时响应      启动异步任务        可能需要1小时+   自动发送
```

**特点：**
- ✅ **即时响应**：指令后立即获得确认，无需等待
- ✅ **后台执行**：长时间任务不阻塞机器人其他功能
- ✅ **结果推送**：完成后自动将结果发送给用户
- ✅ **多任务支持**：可同时执行多个不同的工作流

### 4. 实际使用案例

#### 案例1：基础工作流执行
```
用户：/dify 每日热点
机器人：正在执行工作流：每日热点...
机器人：已启动工作流：每日热点

工作流正在后台执行，可能需要一些时间完成。您可以继续与其他指令互动。
```

#### 案例2：带参数执行
```
用户：/dify 每日热点 result_num=10
机器人：正在执行工作流：每日热点 result_num=10...
机器人：已启动工作流：每日热点

工作流正在后台执行，可能需要一些时间完成。您可以继续与其他指令互动。
```

#### 案例3：工作流执行完成
```
机器人：工作流 '每日热点' 执行完成：

今日热点新闻：
1. 科技新闻标题...
2. 财经新闻标题...
3. 体育新闻标题...
...
```

## 高级功能

### 1. 多工作流并行执行

用户可以同时启动多个不同的工作流：

```
/dify 每日热点
/dify 新闻摘要
/dify 文本翻译
```

每个工作流都在独立的后台任务中执行，互不干扰。

### 2. 动态参数覆盖

运行时覆盖默认配置：

```bash
# 使用默认参数
/dify 每日热点

# 覆盖新闻数量
/dify 每日热点 result_num=20

# 同时覆盖多个参数
/dify 每日热点 result_num=15 language=zh-CN
```

### 3. 错误处理示例

#### 工作流不存在：
```
用户：/dify 不存在的工作流
机器人：工作流 '不存在的工作流' 不存在。

可用工作流：
1. 每日热点 - 获取每日热点新闻
2. 新闻摘要 - 生成新闻摘要

发送 /dify list 查看详细信息。
```

#### 参数格式错误：
```
用户：/dify 每日热点 invalid_param
机器人：参数解析失败 invalid_param
```

#### 网络连接失败：
```
用户：/dify 每日热点
机器人：抱歉，启动工作流 '每日热点' 时遇到了问题：网络请求失败
```

## 错误处理

系统具备完善的错误处理机制：

1. **工作流不存在**：提示可用工作流列表
2. **参数格式错误**：提示正确格式
3. **网络错误**：自动重试和错误报告
4. **执行失败**：发送详细错误信息

## 扩展新工作流

### 添加新工作流步骤：

1. 在 `DIFY_WORKFLOWS` 中添加配置
2. 重启机器人
3. 使用 `/dify list` 验证
4. 开始使用新工作流

### 示例：添加新闻摘要工作流

```python
"新闻摘要": {
    "api_url": "http://your-server/v1/chat-messages",
    "api_key": "app-your-news-key",
    "default_inputs": {
        "source": "news_api",
        "max_length": 500,
        "language": "zh-CN"
    },
    "description": "生成新闻摘要"
}
```

## 技术实现

### 1. 系统架构

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   XMPP消息处理   │ -> │   指令解析器      │ -> │   工作流管理器   │
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                       │                       │
         v                       v                       v
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   参数验证      │    │   配置加载       │    │   异步执行器     │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

### 2. 核心组件

#### 指令解析器 (`handle_dify_command`)
- 解析工作流名称和参数
- 验证工作流是否存在
- 处理参数类型转换
- 启动异步执行任务

#### 异步执行器 (`execute_dify_workflow_async`)
- 在后台线程池中执行HTTP请求
- 处理流式响应数据
- 实现超时控制和错误处理
- 自动推送执行结果

#### 配置管理器
- 动态加载工作流配置
- 支持热配置更新
- 参数验证和类型检查

### 3. 异步处理机制

```python
# 主线程：立即响应
async def handle_dify_command(self, msg):
    # 立即回复确认
    msg.reply("已启动工作流...").send()

    # 创建后台任务
    asyncio.create_task(
        self.execute_dify_workflow_async(workflow_name, inputs, msg)
    )

# 后台任务：异步执行
async def execute_dify_workflow_async(self, workflow_name, inputs, msg):
    # 在线程池中执行HTTP请求
    response = await loop.run_in_executor(
        None, lambda: requests.post(api_url, ...)
    )

    # 处理响应并推送结果
    msg.reply(f"执行完成：{result}").send()
```

## 最佳实践

### 1. 工作流设计建议

#### 适合的工作流类型：
- ✅ **数据采集**：新闻抓取、数据收集
- ✅ **内容生成**：文章写作、代码生成
- ✅ **数据处理**：文本分析、格式转换
- ✅ **定时任务**：日报生成、定期汇总

#### 不适合的工作流类型：
- ❌ **实时交互**：需要即时响应的任务
- ❌ **简单查询**：几秒内能完成的简单任务
- ❌ **频繁调用**：每分钟都要执行的任务

### 2. 配置优化建议

#### API地址配置：
```python
# 推荐：使用环境变量
"api_url": os.getenv("DIFY_API_URL", "http://localhost:8080/v1/chat-messages")

# 避免：硬编码敏感信息
"api_key": "your-secret-key"  # 应使用环境变量
```

#### 参数设计：
```python
"default_inputs": {
    # 使用有意义的默认值
    "max_items": 10,
    "timeout": 300,
    "retry_count": 3,

    # 避免空值或无效值
    "output_format": "json",  # 而不是 ""
    "enable_cache": True,    # 而不是 None
}
```

### 3. 监控和维护

#### 日志监控：
```bash
# 查看机器人日志
tail -f xmpp_bot.log

# 过滤Dify相关日志
tail -f xmpp_bot.log | grep -i dify
```

#### 健康检查：
```
/status  # 查看机器人整体状态
/dify list  # 验证工作流配置
```

## 性能优化

### 1. 并发控制

系统默认支持多个工作流并行执行，但建议：

- **小型服务器**：同时运行工作流数量 ≤ 3
- **中型服务器**：同时运行工作流数量 ≤ 10
- **大型服务器**：根据资源情况调整

### 2. 内存管理

- 自动清理长时间运行的工作流会话
- 限制单个工作流的最大响应长度（4000字符）
- 定期清理过期的执行结果缓存

### 3. 网络优化

- 使用连接池复用HTTP连接
- 设置合理的超时时间（默认30秒）
- 实现指数退避的重试机制

## 安全考虑

### 1. 密钥管理

```python
# 推荐：使用环境变量
import os

DIFY_WORKFLOWS = {
    "工作流名": {
        "api_key": os.getenv("DIFY_API_KEY"),
        # 其他配置...
    }
}
```

### 2. 输入验证

- 所有用户输入的参数都会进行类型验证
- 防止注入攻击和恶意参数
- 限制参数值的长度和范围

### 3. 访问控制

- 验证用户身份和权限
- 记录所有工作流执行日志
- 监控异常使用模式

## 扩展开发

### 1. 添加新指令类型

如需添加新的指令类型，可以参考现有代码：

```python
elif command.startswith("/new_command"):
    await self.handle_new_command(msg)
```

### 2. 自定义响应处理

可以继承 `OpenAI_XMPP_Bot` 类并重写相关方法：

```python
class CustomBot(OpenAI_XMPP_Bot):
    async def execute_dify_workflow_async(self, workflow_name, inputs, msg):
        # 自定义执行逻辑
        result = await super().execute_dify_workflow_async(workflow_name, inputs, msg)

        # 自定义结果处理
        return self.process_custom_result(result)
```

### 3. 集成其他服务

可以参考Dify集成的模式，添加其他AI服务：

```python
# 在 handle_command 方法中添加
elif command.startswith("/huggingface "):
    await self.handle_huggingface_command(msg)
```

## 更新日志

### v1.0.0 (2025-10-06)
- ✅ 初始版本发布
- ✅ 支持多工作流配置
- ✅ 实现异步执行机制
- ✅ 添加参数覆盖功能
- ✅ 完善错误处理系统
- ✅ 提供完整文档和示例

## 贡献指南

欢迎提交Issue和Pull Request来改进这个系统！

### 报告问题：
1. 详细描述问题现象
2. 提供错误日志和配置信息
3. 说明复现步骤

### 提交改进：
1. Fork项目仓库
2. 创建功能分支
3. 提交变更和测试
4. 创建Pull Request

## 许可证

本项目遵循开源许可证，详见LICENSE文件。

---

**如有问题或建议，请发送消息与我们联系！** 🚀
