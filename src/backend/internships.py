"""FlowCalendar's local leader. ACPs executes searches; only explicit actions persist."""

import asyncio
from collections import OrderedDict
from datetime import datetime, timezone, timedelta
from functools import lru_cache
from html import escape
import json
import os
import re
from threading import Lock
from typing import TypedDict
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid4, uuid5

from flask import Blueprint, jsonify
from sqlalchemy.exc import IntegrityError

from internship_runtime import enabled, runtime
from extension import db
from models import Content, Document, Project, TodoTask

internships = Blueprint("internships", __name__, url_prefix="/api/internships")
_previews = OrderedDict()
_guard = Lock()
_project_id = "internship-catcher"


def is_internship_request(message):
    if not isinstance(message, str):
        return False
    text = message.strip()
    if text.startswith(("/实习 ", "/实习精筛 ", "/intern ")):
        return True
    return bool(
        "实习" in text and re.search("搜|找|检索|收集|抓取|小红书.*查", text)
        and not re.search("已有|已保存|我的文档|历史记录|日历里|提醒我|(?:别|不要|不用|无需).{0,5}(?:搜|找|检索|收集|抓取)", text)
    )


def parse_request(message):
    from internship_catcher import CollectionRequest, SearchRequest

    text = re.sub(r"^/(?:实习精筛|实习|intern)\s+", "", message.strip())
    period = re.search(r"(?:最近|近|过去)?\s*(\d+|[一二两三四五六七八九十半])\s*(天|周|个月|月)", text)
    days = 30
    if period:
        count, unit = period.groups()
        n = int(count) if count.isdigit() else dict(zip("一二两三四五六七八九十半", [1,2,2,3,4,5,6,7,8,9,10,0.5]))[count]
        days = int(n * {"天": 1, "周": 7, "月": 30, "个月": 30}[unit])
        text = text[:period.start()] + text[period.end():]
    if not 1 <= days <= 365:
        raise ValueError("时间范围请设为 1 至 365 天。")
    pieces = re.split(r"[，,。；;！!？?]|优先|最好|并把|然后|整理到|保存到", text)
    subject = next((part for part in pieces if "实习" in part), pieces[0])
    preferences = [p.strip() for p in pieces if p != subject and p.strip()]
    subject = re.sub(r"请|帮我|给我|麻烦|在小红书上?|小红书|最近|最新|找一找|搜一搜|找找|搜搜|"
                     r"查找|搜索|检索|搜集|收集|抓取|找|搜|一下|一些|有没有|精筛|岗位|信息|的|实习", " ", subject)
    subject = " ".join(subject.split())
    if not subject:
        raise ValueError("请写明要找的方向，例如“找近两周北京的大模型实习”。")
    if not message.strip().startswith("/实习精筛 "):
        limit = min(6, max(1, int(os.getenv("FLOW_COLLECT_LIMIT", "6"))))
        return CollectionRequest(queries=[f"{subject} 实习"], days=days, limit=limit)
    cities = re.findall("北京|上海|深圳|杭州|广州|南京|成都|武汉|西安|苏州|天津|重庆|合肥", subject)
    for city in cities:
        subject = subject.replace(city, " ")
    return SearchRequest(
        directions=[subject.strip() or "实习"], locations=cities, days=days,
        allow_remote="远程" in message and "不接受远程" not in message,
        preferences=preferences,
    )


def source_link(value):
    try:
        parsed = urlsplit(value)
        if parsed.scheme == "https" and parsed.hostname in {"www.xiaohongshu.com", "xiaohongshu.com"}:
            return f"https://{parsed.hostname}{parsed.path}"
    except ValueError:
        pass
    return ""


def preview(criteria, result, trace):
    reviewed = hasattr(result, "records")
    items = []
    for row in result.records if reviewed else result.notes:
        date = row.published_at.strftime("%Y-%m-%d") if row.published_at else "日期待核实"
        if reviewed:
            title = f"{row.organization} · {row.position}"
            detail = "\n".join(filter(None, [
                row.location, row.summary, row.match_reason,
                "投递方式：" + "、".join(row.application_channels) if row.application_channels else "",
                *[f"{e.field}：{e.quote}" for e in row.evidence],
            ]))
        else:
            title = row.title.strip() or next(iter(row.text.strip().splitlines()), "未命名笔记")[:60]
            detail = row.text or "正文为空，请到原帖核实。"
        items.append(dict(title=title, detail=detail, date=date, url=source_link(row.source_url),
                          key=f"{row.note_id}:{title}" if reviewed else row.note_id,
                          status=row.match_status if reviewed else "待核实"))
    label = " · ".join(criteria.locations + criteria.directions) if reviewed else criteria.queries[0]
    demo = os.getenv("FLOW_INTERNSHIP_DEMO") == "1"
    return dict(id=uuid4().hex, title=label[:65], days=criteria.days, reviewed=reviewed, demo=demo,
                items=items, warnings=result.warnings, details=result.details_used, trace=trace)


class State(TypedDict, total=False):
    message: str
    criteria: object
    result: object
    trace: list[str]


@lru_cache(maxsize=1)
def workflow():
    from langgraph.config import get_stream_writer
    from langgraph.graph import StateGraph, START, END
    from internship_catcher.acps.leader import delegate

    def plan(state):
        criteria = parse_request(state["message"])
        get_stream_writer()({"type": "progress", "message": "正在发现实习抓手…"})
        return {"criteria": criteria}

    def search(state):
        writer = get_stream_writer()
        trace = []

        def progress(line):
            trace.append(line)
            label = "已发现实习抓手，正在连接…" if line.startswith("ADP") else (
                "已收到结果，正在整理…" if line.endswith("completed") else "实习抓手正在检索…"
            )
            writer({"type": "progress", "message": label})

        folder, port = runtime.endpoint()
        result = asyncio.run(delegate(state["criteria"], folder=folder, directory_port=port,
                                      progress=progress))
        return {"result": result, "trace": trace}

    def present(state):
        report = preview(state["criteria"], state["result"], state["trace"])
        if report["items"]:
            with _guard:
                _previews[report["id"]] = report
                if len(_previews) > 32:
                    _previews.popitem(last=False)
        get_stream_writer()({"type": "internships", "data": report})
        return {}

    graph = StateGraph(State)
    for name, node in [("plan", plan), ("search", search), ("present", present)]:
        graph.add_node(name, node)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "search")
    graph.add_edge("search", "present")
    graph.add_edge("present", END)
    return graph.compile()


def stream_internships(message):
    try:
        if not enabled():
            raise RuntimeError("Disabled")
        for event in workflow().stream({"message": message}, stream_mode="custom"):
            yield json.dumps(event, ensure_ascii=False) + "\n"
    except Exception as exc:
        if str(exc) == "LoginRequired":
            yield json.dumps({"type": "login_required"}) + "\n"
            return
        reasons = {
            "Disabled": "实习抓手已关闭，可在设置中开启。",
            "VerificationRequired": "小红书要求人工验证，请暂停采集并按平台提示处理。",
            "Timeout": "实习抓手正在处理其他请求，请稍后再试。",
            "SearchFailed": "检索未完成。请检查采集服务，精筛模式还需配置模型密钥。",
        }
        text = reasons.get(str(exc), "未能连接实习抓手，请检查 ACPs 服务、证书和依赖。")
        if type(exc) is ValueError and str(exc).startswith(("时间范围", "请写明")):
            text = str(exc)
        if isinstance(exc, TimeoutError):
            text = "检索超时，请稍后重试。"
        if "Collector busy" in str(exc):
            text = reasons["Timeout"]
        yield json.dumps({"type": "text", "message": text}, ensure_ascii=False) + "\n"


def render_report(report, title):
    mode = "模型筛选" if report["reviewed"] else "仅采集文字，未审核岗位或配图"
    html = [f"<h1>{escape(title)}</h1>", f"<p>近 {report['days']} 天 · {mode}</p>"]
    for warning in report["warnings"]:
        html.append(f"<p>提示：{escape(warning)}</p>")
    for item in report["items"]:
        link = f' · <a href="{escape(item["url"])}">查看原帖</a>' if item["url"] else ""
        html.extend([f"<h2>{escape(item['title'])}</h2>",
                     f"<p>{item['date']} · {escape(item['status'])}{link}</p>",
                     "<p>" + escape(item["detail"]).replace("\n", "<br>") + "</p>"])
    return "".join(html)


@internships.post("/<report_id>/save")
def save(report_id):
    with _guard:
        report = _previews.get(report_id)
    if not report:
        return jsonify(error="预览已过期，请重新检索。"), 404
    doc_id = "ic-" + report_id
    doc = db.session.get(Document, doc_id)
    if doc and doc.deleted_at:
        return jsonify(error="文档已在回收站，请先恢复。"), 409
    if not doc:
        project = db.session.get(Project, _project_id)
        if not project:
            project = Project(id=_project_id, name="实习信息", documents=[], projects=[])
            db.session.add(project)
        stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%m月%d日")
        title = ("[演示] " if report["demo"] else "") + f"{stamp} · {report['title']}"
        doc = Document(id=doc_id, project_id=_project_id, title=title, event_name="")
        project.documents = [doc_id, *(project.documents or [])]
        db.session.add_all([doc, Content(id=doc_id, content=render_report(report, title))])
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            doc = db.session.get(Document, doc_id)
            if not doc:
                return jsonify(error="目录发生变化，请重试。"), 409
    return jsonify(id=doc.id, title=doc.title)


@internships.post("/<report_id>/todo/<int:index>")
def todo(report_id, index):
    with _guard:
        report = _previews.get(report_id)
    if not report or index >= len(report["items"]):
        return jsonify(error="预览已过期，请重新检索。"), 404
    item = report["items"][index]
    task_id = uuid5(NAMESPACE_URL, "internship:" + item["key"]).hex
    task = db.session.get(TodoTask, task_id)
    if not task:
        task = TodoTask(id=task_id, project_id="daily_todos", title=("投递跟进 · " + item["title"])[:200],
                        tag="", priority=0, date=datetime.now(timezone.utc).replace(tzinfo=None))
        db.session.add(task)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            if not db.session.get(TodoTask, task_id):
                return jsonify(error="未能添加待办。"), 409
    return jsonify(id=task_id)


@internships.after_request
def private_response(response):
    response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                             "X-Frame-Options": "DENY"})
    return response


@internships.post("/open")
def open_note():
    from note_links import open_note as resolve
    return resolve()


@internships.post("/login")
@internships.post("/login/status")
def login():
    from note_links import login as authenticate
    return authenticate()
