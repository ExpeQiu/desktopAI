# Desktop Ticker Widget (Python Version)

这是一个基于 Python (Tkinter) 的 macOS 桌面小组件，用于定时显示 CSV 文件中的名言，并集成了 AI 互动功能。

## ✨ 功能特点

*   **轻量级**：核心功能使用 Python 内置库，新增 AI 功能依赖 `requests`。
*   **无边框悬浮**：美观的半透明卡片设计，始终置顶。
*   **自动刷新**：默认每 **15 分钟** 随机切换一条内容。
*   **🤖 AI 灵魂拷问**：每隔一段时间（默认 20 分钟），AI 会向你抛出一个深刻的问题。
    *   **✏️ 回答**：你可以输入你的思考并保存。
    *   **🤔 Pass**：如果你选择跳过，AI 会给出它的见解。
    *   **📝 记录**：所有问答记录会自动保存到 `journal.csv`。
*   **📅 日历功能**：点击日历图标可展开/收起日历，点击日期可打开日记窗口。
*   **📝 日记功能**：
    *   **自动保存**：每 30 秒自动保存日记内容，防止数据丢失。
    *   **iCloud 同步**：日记自动保存到 iCloud Obsidian 目录，支持跨设备同步。
    *   **心情记录**：可选择心情表情符号。
    *   **AI 分析**：使用 AI 分析日记内容，提供总结和启发。
*   **交互支持**：
    *   🖱️ **拖拽**：按住组件任意位置可拖动。
    *   👆 **点击**：点击文字可手动刷新内容（名言模式下）。
    *   ❌ **关闭**：在组件上点击**右键**即可退出程序。

## 🚀 快速开始

### 1. 安装依赖

如果您想使用 AI 功能，请确保安装了 `requests` 库：

```bash
pip3 install requests
```

### 2. 配置 API (可选)

为了获得真实的 AI 体验，建议配置 OpenAI API Key。如果不配置，程序将使用内置的模拟数据运行。

**方法 A：设置环境变量**

```bash
export OPENAI_API_KEY="sk-..."
```

**方法 B：修改代码**

打开 `widget.py`，找到 `API_KEY` 变量并填入您的 Key：

```python
API_KEY = "sk-..."
```

### 3. 运行组件

在终端中执行以下命令启动：

```bash
cd DesktopTicker
./start_widget.sh
```

或者直接使用 Python 运行：

```bash
python3 widget.py
```

## 📂 数据文件说明

*   `quotes.csv`: 存放名言金句，格式：`ID,Content,Author`。
*   `journal.csv`: (自动生成) 存放您与 AI 的问答记录，格式：`Timestamp,Question,Answer,Source`。
*   `diary/`: (本地备份) 如果 iCloud 目录不可访问，日记会保存在此目录。
*   `journals/`: (自动生成) 按日期组织的日记 Markdown 文件。

### iCloud 集成

日记默认保存到：
```
~/Library/Mobile Documents/iCloud~md~obsidian/Documents/expe/myKW/1.Everyday/
```

如果 iCloud 目录不可访问（权限问题），程序会自动回退到本地 `diary/` 目录。窗口顶部会显示当前使用的存储位置（📁 iCloud Obsidian 或 📁 本地存储）。

## 🛠️ 高级配置

您可以编辑 `widget.py` 文件顶部的配置项：

*   `QUOTE_INTERVAL_MS`: 名言刷新间隔（毫秒，默认 15 分钟）。
*   `QUESTION_INTERVAL_MS`: AI 提问间隔（毫秒，默认 20 分钟）。
*   `API_URL`: 如果使用其他兼容 OpenAI 接口的服务，可修改此地址。

### 自动启动设置

运行以下命令设置开机自动启动：

```bash
cd /Volumes/Lexar/git/01idea/lingg
python3 setup_autostart.py
```

管理自动启动：
```bash
cd DesktopTicker
./autostart.sh start    # 启用自动启动
./autostart.sh stop     # 禁用自动启动
./autostart.sh status   # 查看状态
```

## 📋 依赖

*   Python 3.x
*   Tkinter (Python 标准库包含)
*   requests (用于 AI API 调用)
