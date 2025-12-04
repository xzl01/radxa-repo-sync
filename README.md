# Radxa Sync Mirror

这个项目用于从 GitHub 仓库的 releases/tag/github-pages 下载 artifact.tar 文件，并自动解压、组织和去重到指定目录。

## 功能

1. 读取包含 GitHub 仓库地址的文件（每行一个地址）
2. 从每个仓库的 `releases/download/github-pages/artifact.tar` 下载文件到 `/tmp` 目录
3. 解压 tar 包并重命名为仓库名
4. 将解压的文件夹移动到 `/mirror/radxa-deb/` 目录，如果存在同名文件夹则先删除
5. **多线程下载**：支持使用 aria2c 进行 16 线程并发下载，显著提升下载速度
6. **自动重试机制**：网络错误、解压失败等操作会自动重试（支持指数退避）
7. **完整日志记录**：所有操作记录到 `/var/log/github-artifacts/` 目录
8. **文件去重**：使用 rdfind 对镜像目录进行硬链接去重，节省磁盘空间
9. **系统服务**：提供 systemd 服务和定时器，支持定时自动同步
10. **打包支持**：支持构建 DEB 和 RPM 安装包

## 安装依赖

### Python 依赖

```bash
pip install -r requirements.txt
```

### aria2c（可选，推荐）

为了获得最佳下载速度，建议安装 aria2c：

**macOS:**

```bash
brew install aria2
```

**Ubuntu/Debian:**

```bash
sudo apt-get install aria2
```

**CentOS/RHEL:**

```bash
sudo yum install aria2
```

如果未安装 aria2c 或未启用 `--aria2c` 参数，脚本会使用标准 HTTP 下载方式。

### rdfind（可选，用于去重）

如果使用 `sync.sh` 脚本，需要安装 rdfind 进行文件去重：

**Ubuntu/Debian:**

```bash
sudo apt-get install rdfind
```

**CentOS/RHEL:**

```bash
sudo yum install rdfind
```

## 使用方法

### 推荐用法（使用 sync.sh）

`sync.sh` 是一个包装脚本，会自动调用 `sync.py` 并在完成后使用 rdfind 进行文件去重：

```bash
./sync.sh
```

可以编辑 `sync.sh` 中的配置变量来自定义行为：

```bash
# Configuration - edit these as needed
REPOS_FILE="${SCRIPT_DIR}/repos.txt"
MIRROR_DIR="/mirror/radxa-deb/"
TMP_DIR="/tmp"
MAX_RETRIES=3
USE_ARIA2C=true
ARIA2C_CONNECTIONS=16
```

### 直接使用 sync.py

```bash
python3 sync.py repos.txt
```

### 启用 aria2c 多线程下载

```bash
python3 sync.py repos.txt --aria2c
```

### 自定义临时目录和目标目录

```bash
python3 sync.py repos.txt --tmp-dir /custom/tmp --mirror-dir /custom/mirror
```

### 自定义重试次数和日志

```bash
python3 sync.py repos.txt \
  --max-retries 5 \
  --log-dir /var/log/github-artifacts \
  --log-level DEBUG
```

### 参数说明

- `input_file`: 必需参数，包含 GitHub 仓库 URL 的文件路径
- `--tmp-dir`: 可选，临时下载目录（默认：`/tmp`）
- `--mirror-dir`: 可选，最终存放目录（默认：`/mirror/radxa-deb/`）
- `--max-retries`: 可选，失败操作的最大重试次数（默认：`3`）
- `--log-dir`: 可选，日志文件存储目录（默认：`/var/log/github-artifacts`）
- `--log-level`: 可选，日志级别，可选值：`DEBUG`, `INFO`, `WARNING`, `ERROR`（默认：`INFO`）
- `--aria2c`: 可选，启用 aria2c 多线程下载（需要安装 aria2c）
- `--aria2c-connections`: 可选，aria2c 并发连接数（默认：`16`）

## 输入文件格式

创建一个文本文件（例如 `repos.txt`），每行一个 GitHub 仓库地址：

```text
https://github.com/owner/repo1
https://github.com/owner/repo2
https://github.com/owner/repo3
```

支持的 URL 格式：

- `https://github.com/owner/repo`
- `https://github.com/owner/repo.git`
- `https://github.com/owner/repo/`

以 `#` 开头的行会被视为注释并忽略。

## 示例

1. 创建仓库列表文件：

```bash
cat > repos.txt << EOF
https://github.com/example/project1
https://github.com/example/project2
EOF
```

2. 运行脚本：

```bash
# 使用包装脚本（推荐，包含去重）
./sync.sh

# 或直接使用 Python 脚本
python3 sync.py repos.txt --aria2c
```

3. 脚本会：

   - 下载 `https://github.com/example/project1/releases/download/github-pages/artifact.tar`
   - 解压到 `/tmp/project1/`
   - 移动到 `/mirror/radxa-deb/project1/`（如果已存在则先删除）
   - 对 project2 重复相同操作
   - （如果使用 sync.sh）运行 rdfind 对镜像目录进行硬链接去重

## 日志功能

脚本会自动记录所有操作到日志文件：

- **日志文件位置**：`/var/log/github-artifacts/download_YYYYMMDD_HHMMSS.log`
- **权限问题**：如果无法写入 `/var/log`，会自动回退到 `~/.github-artifacts/logs/`
- **日志内容**：
  - 文件日志：记录所有 DEBUG 级别及以上的详细信息
  - 控制台输出：只显示 INFO 级别及以上的重要信息
- **日志格式**：`时间戳 - 模块名 - 日志级别 - 消息内容`

### 日志示例

```log
2024-12-04 11:20:00 - github_artifacts - INFO - Logging initialized. Log file: /var/log/github-artifacts/download_20241204_112000.log
2024-12-04 11:20:00 - github_artifacts - INFO - Reading repository URLs from: repos.txt
2024-12-04 11:20:00 - github_artifacts - INFO - Found 3 repository URL(s)
2024-12-04 11:20:01 - github_artifacts - INFO - Downloading from: https://github.com/owner/repo/releases/download/github-pages/artifact.tar
2024-12-04 11:20:05 - github_artifacts - INFO - ✓ Downloaded successfully to /tmp/repo.tar
```

## 多线程下载（aria2c）

脚本支持使用 aria2c 进行多线程并发下载，显著提升下载速度：

### 工作原理

- **自动检测**：脚本启动时自动检测系统是否安装 aria2c
- **智能切换**：如果 aria2c 可用，自动使用多线程下载；否则使用标准 HTTP 下载
- **自动回退**：如果 aria2c 下载失败，自动切换到标准下载方式

### aria2c 优化参数

- **16 个并发连接**：每个服务器最多 16 个连接
- **文件分片**：将文件分成 16 个部分并行下载
- **断点续传**：支持中断后继续下载
- **自动重试**：内部重试机制，提高成功率

### 性能对比

| 下载方式 | 典型速度 | 适用场景 |
|---------|---------|---------|
| aria2c（16线程） | 10-50 MB/s | 推荐，适合大文件和网络良好的环境 |
| 标准 HTTP | 1-5 MB/s | 备用方案，兼容性好 |

### 启用 aria2c

aria2c 默认不启用，需要显式使用 `--aria2c` 参数：

```bash
# 启用 aria2c
python3 sync.py repos.txt --aria2c

# 自定义连接数
python3 sync.py repos.txt --aria2c --aria2c-connections 8
```

## 重试机制

脚本内置智能重试功能，自动处理临时性错误：

### 重试策略

- **下载操作**：最多重试 3 次（可配置），延迟 1s → 2s → 4s（指数退避）
- **解压操作**：最多重试 2 次，延迟 1s → 2s
- **移动操作**：最多重试 2 次，延迟 1s → 2s

### 重试触发条件

- 网络连接超时或中断
- HTTP 错误（404, 500 等）
- 文件系统临时错误
- tar 文件损坏（会重新下载）

### 重试日志示例

```log
⚠ Attempt 1/4 failed: HTTPSConnectionPool(host='github.com', port=443): Read timed out.
⏳ Retrying in 1 seconds...
```

## 注意事项

- 确保有足够的磁盘空间用于下载和解压
- 确保有权限写入 `/tmp` 和 `/mirror` 目录
- 如果无法写入 `/var/log`，日志会自动保存到用户主目录
- 如果下载失败（重试后仍失败），脚本会继续处理下一个仓库
- 脚本会自动清理临时的 tar 文件
- 每次运行都会生成新的日志文件，便于追踪历史记录

## 错误处理

- 如果某个仓库的 artifact.tar 不存在或无法访问，脚本会自动重试
- 重试失败后会显示错误信息并继续处理下一个仓库
- 最后会显示成功和失败的统计信息，包括失败的仓库列表
- 所有错误都会记录到日志文件中，便于后续排查
- 如果有任何失败，脚本会以非零状态码退出

## Systemd 服务

项目提供了 systemd 服务和定时器，支持定时自动同步。

### 安装服务

```bash
# 复制服务文件
sudo cp sync-mirror.service /lib/systemd/system/
sudo cp sync-mirror.timer /lib/systemd/system/

# 重新加载 systemd
sudo systemctl daemon-reload

# 启用并启动定时器（每 8 小时运行一次）
sudo systemctl enable sync-mirror.timer
sudo systemctl start sync-mirror.timer
```

### 手动运行服务

```bash
sudo systemctl start sync-mirror.service
```

### 查看服务状态

```bash
# 查看定时器状态
sudo systemctl status sync-mirror.timer

# 查看服务日志
journalctl -u sync-mirror.service
```

## 打包

项目支持构建 DEB 和 RPM 安装包：

```bash
./build-packages.sh
```

构建完成后，安装包位于 `build/` 目录：

- `sync-mirror_2.0.0_all.deb` - Debian/Ubuntu 安装包
- `sync-mirror-2.0.0-1.noarch.rpm` - RHEL/CentOS 安装包

### 安装 DEB 包

```bash
sudo dpkg -i build/sync-mirror_2.0.0_all.deb
```

### 安装 RPM 包

```bash
sudo rpm -i build/sync-mirror-2.0.0-1.noarch.rpm
```

安装后：

- 程序安装到 `/opt/sync-mirror/`
- 配置文件位于 `/etc/sync-mirror/repos.txt`
- systemd 服务自动安装
