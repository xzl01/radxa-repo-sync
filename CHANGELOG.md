# 更新日志

## v2.0.0 - 2024-12-04

### 新增功能

#### 🔄 智能重试机制
- 为所有关键操作添加自动重试功能
- 支持指数退避策略（1s → 2s → 4s）
- 可通过 `--max-retries` 参数自定义重试次数
- 自动清理失败操作产生的临时文件

**重试策略：**
- 下载操作：最多重试 3 次（可配置）
- 解压操作：最多重试 2 次
- 移动操作：最多重试 2 次

#### 📝 完整日志系统
- 自动记录所有操作到日志文件
- 日志文件位置：`/var/log/github-artifacts/download_YYYYMMDD_HHMMSS.log`
- 权限不足时自动回退到用户主目录：`~/.github-artifacts/logs/`
- 双重输出：
  - 文件日志：记录所有 DEBUG 级别详细信息
  - 控制台输出：只显示 INFO 级别重要信息
- 可通过 `--log-level` 参数调整日志级别（DEBUG/INFO/WARNING/ERROR）

**新增命令行参数：**
- `--max-retries`: 设置最大重试次数（默认：3）
- `--log-dir`: 设置日志文件目录（默认：`/var/log/github-artifacts`）
- `--log-level`: 设置日志级别（默认：INFO）

### 改进功能

- 所有 print 语句替换为 logger 调用，统一日志管理
- 增强错误信息，包含详细的失败原因和重试进度
- 在摘要中显示失败的仓库列表
- 更好的错误处理和资源清理

### 使用示例

```bash
# 基本使用（使用默认重试和日志设置）
python3 download_github_artifacts.py repos.txt

# 自定义重试次数
python3 download_github_artifacts.py repos.txt --max-retries 5

# 自定义日志位置和级别
python3 download_github_artifacts.py repos.txt \
  --log-dir /custom/log/path \
  --log-level DEBUG

# 完整配置
python3 download_github_artifacts.py repos.txt \
  --tmp-dir /tmp \
  --mirror-dir /mirror \
  --max-retries 5 \
  --log-dir /var/log/github-artifacts \
  --log-level INFO
```

## v1.0.0 - 初始版本

### 基础功能
- 从 GitHub releases 下载 artifact.tar
- 自动解压和组织文件
- 批量处理多个仓库
- 基本错误处理
