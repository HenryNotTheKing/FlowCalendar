# Find internships in FlowCalendar

[简体中文](internships.md) · **English**

Internship Catcher is enabled by default. The local agents start on demand. Opening the calendar does not contact Xiaohongshu.

## Start

On Windows, extract the complete bundle and launch `Flow Calendar.exe`. Install Chrome for live searches. If prompted in chat, scan the QR code with the Xiaohongshu app, approve the sign-in and click **继续本次检索**. Follow any verification steps required by Xiaohongshu.

For development, follow [the setup instructions](../README.md) in this repository. Run `python scripts/run_internships.py` and visit [localhost:5173](http://localhost:5173/). This uses your local calendar. Use `--demo` for an isolated database, fictional posts and simulated model output. The demo still uses real ACPs discovery, mutual TLS and task calls. Press Ctrl+C to exit.

## Try the workflow

1. Open chat with the paper plane. Select the text example, edit it and press Enter. Try `/实习 北京 大模型 近14天`. Text collection needs no API key. It returns up to six posts and skips image analysis.
2. Expand **ACPs 协作记录** to see discovery and task progress. In live mode, **查看原帖** opens the post in a browser, which may require a separate sign-in.
3. Select **今日跟进** for a follow-up today. This is not an application deadline. Save the report under **实习信息** and select **打开文档** to edit it.
4. Try `/实习精筛 北京 大模型实习，优先发论文` to request structured screening and supporting quotes. Configure DeepSeek in Settings or via `DEEPSEEK_API_KEY` first. This mode sends criteria and candidate text to the configured service and may incur charges.

![Example search](screenshots/internships.png)

## Data and architecture

Only explicit save and follow-up actions write calendar records. Disabling **实习抓手** in Settings stops the agents and blocks search, login and link resolution. Existing documents, tasks and the browser session shared with the standalone catcher remain intact.

Short-lived navigation parameters stay in memory for up to ten minutes. Older links use the query and title to find an exact post ID match. Deleted, private or unlisted posts may be unavailable.

FlowCalendar plans a request in LangGraph, discovers a partner via ADP, and uses AIP Start and Get for `internship.collect` or `internship.search`. Temporary local certificates authenticate both ends. See the [pinned dependency](../src/backend/requirements-internships.txt), [protocol notes](https://github.com/dymm9977/Internship_Catcher/blob/f22110367000829f7ddbad42d7ca33440fd06c30/docs/acps.md) and [MIT notice](Internship-Catcher-LICENSE.txt) for the adapted fixtures and worker startup.

## Verify

Run `python scripts/test_internships_ui.py` with `FLOW_BROWSER=chrome` for web checks. After building, run `python scripts/test_first_login.py --packaged --ui` to verify the QR card, simulated sign-in and redirect, then `python scripts/test_desktop.py` for a desktop test in a temporary profile.
