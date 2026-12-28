# 在 FlowCalendar 里找实习

**简体中文** · [English](internships.en.md)

输入“帮我找近两周北京的大模型实习”，在聊天中核对笔记，再选择保存到文档或添加今日跟进。默认只收集文字，无需模型密钥。

## 开始使用

Windows 桌面版解压后运行 `Flow Calendar.exe`。实习抓手默认开启，在设置中可以关闭。打开日历不会启动实习智能体，也不会访问小红书。请先安装 Chrome，首次检索按聊天提示用小红书 App 扫码，确认登录后点“继续本次检索”。若平台要求验证，先按官方提示处理。

从源码运行只需本仓库。按[安装说明](../README.md)准备依赖，在根目录执行 `python scripts/run_internships.py`，访问 [localhost:5173](http://localhost:5173/)。默认使用本机日历数据。按 Ctrl+C 退出。

课堂展示可用 `python scripts/run_internships.py --demo`。演示使用独立数据库、虚构笔记与模拟模型，保留真实的服务发现、双向证书认证和任务通信，无需登录或密钥。

## 一次完整的操作

点击右下角的纸飞机，修改城市、方向和时间范围。示例会填入输入框，按回车才会发送。

1. 选“仅采集文字”，按回车。展开“ACPs 协作记录”，查看能力发现、任务编号和完成状态。
2. 点“今日跟进”，在待办页查看当天的跟进任务。它不代表投递截止日。
3. 点“保存到「实习信息」”，再点“打开文档”。文档保存在笔记页的“实习信息”项目中，可继续编辑。
4. 发送 `/实习精筛 北京 大模型预训练实习，优先发论文`，对比岗位、匹配理由与原文证据。

![实习检索示例](screenshots/internships.png)

## 检索与隐私

- `/实习 北京 大模型 近14天` 默认只采集文字，最多展示 6 篇。无需模型密钥，图片中的要求需自行核实。
- `/实习精筛 北京 大模型实习，优先发论文` 会将检索条件与候选正文发给配置的 DeepSeek 服务，可能产生费用。先在设置里配置密钥，或设置 `DEEPSEEK_API_KEY`。日期范围为 1 至 365 天。
- 只有点保存或跟进时才写入日历。关闭开关会停用实习检索、扫码与原帖解析，保留已保存的笔记和待办。采集浏览器与独立抓手共享登录状态，关闭开关不会退出小红书。
- 在卡片或已存文档点“查看原帖”，用系统浏览器打开对应笔记。浏览器可能需要单独登录。跳转参数仅在内存缓存 10 分钟，不写入文档或 ACPs 结果。过期后用原查询和标题重新查找，仅打开 ID 完全一致的笔记。已删除、私密或不可检索的笔记可能无法打开。

## 智能体如何协作

| 角色 | 职责 |
| --- | --- |
| FlowCalendar 主智能体 | 用 LangGraph 规划请求、委托任务、生成预览，用户确认后写入日历系统 |
| 本地发现服务 | 接收实习抓手的能力描述，通过 ADP 返回匹配的服务地址 |
| 实习抓手协作智能体 | 通过 AIP 接收任务并返回结构化结果。文字采集使用 `internship.collect`，精筛使用 `internship.search` |

[协议实现](https://github.com/dymm9977/Internship_Catcher/blob/f22110367000829f7ddbad42d7ca33440fd06c30/docs/acps.md)基于北邮 ACPs SDK 2.2.0。首次检索时生成临时证书，服务只在本机运行。主智能体发起 Start，再通过 Get 查询状态和读取结果。聊天中显示的记录来自本次通信。登录态和抓手密钥留在采集端。

## 验证

激活专用环境后运行 `python scripts/test_internships_ui.py` 验证开关、检索、文档和待办。使用系统 Chrome 时先在 PowerShell 设置 `$env:FLOW_BROWSER="chrome"`。执行前端构建后运行 `python scripts/test_first_login.py --ui` 可用模拟浏览器服务验证二维码显示、继续检索和原帖跳转。已打包时追加 `--packaged` 可直接验证随包后端。`python scripts/test_desktop.py` 用临时用户目录检查已打包的应用。

依赖版本固定在 [requirements-internships.txt](../src/backend/requirements-internships.txt)。演示数据与进程管理参考 [Internship Catcher](https://github.com/dymm9977/Internship_Catcher)，遵循 [MIT 许可](Internship-Catcher-LICENSE.txt)。
