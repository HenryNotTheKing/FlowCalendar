<div align="center">

# FlowCalendar

**内置实习抓手 · Internship Catcher** · [中文指南](docs/internships.md) · [English guide](docs/internships.en.md)

在聊天中找小红书实习帖，查看原帖，保存为笔记或加入每日待办。默认开启，仅在发起请求时启动。文字采集无需模型密钥。

Find internships in chat, open the original posts, save notes and track applications. Enabled by default and started on demand. Text collection needs no model key.

**一款 AI 驱动的桌面端日程 / 待办 / 笔记一体化工作台**
**An AI-powered all-in-one calendar · todo · notebook desktop workspace**

[![Electron](https://img.shields.io/badge/Electron-30-47848F?logo=electron&logoColor=white)](https://www.electronjs.org/)
[![Vue 3](https://img.shields.io/badge/Vue-3-4FC08D?logo=vue.js&logoColor=white)](https://vuejs.org/)
[![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)](https://vitejs.dev/)
[![Flask](https://img.shields.io/badge/Flask-Python-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.6-1C3C3C)](https://www.langchain.com/langgraph)
[![Bilibili](https://img.shields.io/badge/Bilibili-演示视频-FB7299?logo=bilibili&logoColor=white)](https://www.bilibili.com/video/BV1oqcrzwEJo/)

[演示视频 Demo](https://www.bilibili.com/video/BV1oqcrzwEJo/) ·
[功能 Features](#-功能亮点--features) ·
[快速开始 Quick Start](#-快速开始--quick-start) ·
[配置 Settings](#-设置中心--settings)

</div>

---

## 简介 / Overview

FlowCalendar 把日历、待办、笔记和一个会聊天的 AI 助手装进同一个桌面应用。
你可以用自然语言、截图、Excel 表格让 AI 帮你抽取并安排日程，所有数据本地持久化，
随时切换 DeepSeek / 通义 DashScope 等大模型，明暗主题一键切换。

FlowCalendar bundles a calendar, a to-do board, a notebook and an AI agent
into one desktop app. Drop natural language, screenshots or spreadsheets into the chat —
the agent extracts events, fills your schedule and indexes everything locally with FAISS.
Switch between DeepSeek / DashScope (Qwen) models on the fly and toggle dark mode with one click.

> 完整功能演示请观看 Bilibili：<https://www.bilibili.com/video/BV1oqcrzwEJo/>

---

## ✨ 功能亮点 / Features

| | |
| --- | --- |
| 📅 **日历日程** Calendar | 周/日视图、分类着色、可重复事件、跨天事件 |
| ✅ **待办看板** To-Do | 项目分组、标签、四级优先级、重复规则、淡入淡出动画 |
| 📝 **笔记文档** Notebook | 富文本（Tiptap）、事件关联、全文检索、外部 Markdown / 图片 / 表格导入 |
| 🤖 **AI 助手** Agent | LangGraph 工作流，文本 / 图片 / 表格三种输入抽取日程，流式回复 |
| **[实习抓手](docs/internships.md)** Internship Catcher | 通过 ACPs 查找小红书实习帖，按需精筛，查看原帖、保存文档、添加跟进 |
| 🔍 **本地 RAG** | FAISS 向量检索，所有笔记内容可被 Agent 引用 |
| ⚙️ **设置中心** Settings | 右上角齿轮入口，配置 DeepSeek / DashScope 的 Base URL、API Key，切换主题 |
| 🎨 **明暗主题** Theme | 即时切换，原生 Windows 标题栏颜色随之同步 |

---

## 🖼 截图 / Screenshots

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/bright.png" width="420" alt="Light theme" /><br/>明亮主题 Light</td>
    <td align="center"><img src="docs/screenshots/dark.png" width="420" alt="Dark theme" /><br/>暗色主题 Dark</td>
  </tr>
  <tr>
    <td colspan="2" align="center"><img src="docs/screenshots/note.png" width="720" alt="Notebook" /><br/>笔记 Notebook</td>
  </tr>
</table>

---

## 🛠 技术栈 / Tech Stack

- **前端 Frontend**：Vue 3 · Pinia · Vue Router · Element Plus · Tiptap · Lucide
- **桌面壳 Desktop**：Electron 30 · vite-plugin-electron
- **构建 Build**：Vite 5 · vue-tsc · electron-builder
- **后端 Backend**：Flask · Flask-SQLAlchemy · SQLite
- **AI / RAG**：LangGraph 0.6 · LangChain · FAISS · DeepSeek · 通义 DashScope (Qwen)

---

## 🚀 快速开始 / Quick Start

### 环境要求 / Prerequisites

开发环境使用 Windows、Python 3.12、Git 和 Node.js 22。真实检索还需要 Chrome。已打包的 Windows 版可直接运行，无需开发工具。

For development, use Windows, Python 3.12, Git and Node.js 22. Live collection requires Chrome. Windows bundles include the backend and its dependencies.

### 1) 安装依赖 / Install

在包含此功能的 FlowCalendar 分支根目录运行以下命令。安装程序会获取指定版本的实习抓手与 ACPs SDK，无需另行克隆。

Run in the root of this branch. The pinned Internship Catcher and ACPs SDK are installed automatically.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r src/backend/requirements-runtime.txt
npm.cmd ci
```

### 2) 启动 / Run

| 运行方式 Mode | 命令 Command |
| --- | --- |
| 网页版 Web · [localhost:5173](http://localhost:5173/) | `python scripts/run_internships.py` |
| 离线演示 Offline demo | `python scripts/run_internships.py --demo` |
| 桌面开发 Desktop development | 先运行 `python src/backend/app.py`，再在另一终端运行 `npm.cmd run dev` |
| Windows x64 安装包 Windows installer | 在上述专用虚拟环境中运行 `npm.cmd run build`，产物在 `build/` |

---

## ⚙️ 设置中心 / Settings

应用顶栏右上角的 **齿轮按钮** 打开设置面板（位于 Windows 原生最小化/最大化/关闭按钮的左侧）：

| 分区 Section | 说明 Description |
| --- | --- |
| **实习抓手 Internship Catcher** | 默认开启，保存后立即生效。Enabled by default. Changes take effect on save. |
| **外观 Appearance** | 明 / 暗主题切换；Windows 标题栏颜色实时同步 |
| **DeepSeek** | 自定义 Base URL 与 API Key（用于 `deepseek-v4-flash`） |
| **通义 DashScope** | 自定义 Base URL 与 API Key（用于 `qwen3-coder-flash` / `qwen-flash` / `qwen-vl-ocr`） |

行为规则：

- API Key 仅以掩码形式回显（如 `sk-2***...c369`）；输入框留空表示**保留旧值**。
- 设置保存在 `~/Documents/FlowCalendar/llm_config.json`。普通日历助手修改模型配置后需重启。
- 模型密钥优先读取本地配置，其次读取环境变量 `DEEPSEEK_API_KEY` 或 `DASHSCOPE_API_KEY`。安装包不含密钥。

---

## 📂 数据存储位置 / Data Locations

日历数据默认保存在 Windows 文档目录。实习抓手的浏览器登录态单独保存在 `~/.internship-catcher/.data/`。备份或分享时请排除登录态和密钥。

```
~/Documents/FlowCalendar/
├── flowcalendar.db        # SQLite 主数据库
├── llm_config.json        # 模型与实习抓手配置
├── faiss_index/           # RAG 向量索引
└── resources/             # 用户上传/转换的外部文档
```

---

## 🤝 贡献 / Contributing

欢迎 Issue 与 PR！建议先在 Issue 中说明你想改动的方向。

1. Fork 本仓库
2. 创建分支：`git checkout -b feat/your-feature`
3. 提交：`git commit -m "feat: ..."`
4. 推送 & 发 PR

---

## 📜 License

MIT © [HenryNotTheKing](https://github.com/HenryNotTheKing)
