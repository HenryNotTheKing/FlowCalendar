"""Local-only, short-lived links for FlowCalendar. No navigation tokens in ACPs or notes."""

from collections import OrderedDict
import os
import re
from threading import Lock
from time import monotonic
from urllib.parse import urlencode

from flask import abort, redirect, render_template_string, request, jsonify

from internship_catcher import InternshipClient
from internship_catcher.tools.xiaohongshu import XiaohongshuClient

from internship_runtime import runtime, enabled, demo
NOTE_ID = re.compile(r"[a-f0-9]{24}")
SITE = "https://www.xiaohongshu.com"


class LinkedSource(XiaohongshuClient):
    """Reuse the exact card from live search. Old documents can recover it by ID."""

    def __init__(self, base_url):
        super().__init__(base_url)
        self.links = OrderedDict()
        self.lock = Lock()

    def search(self, keyword):
        cards = super().search(keyword)
        with self.lock:
            for card in cards:
                if card.xsec_token and NOTE_ID.fullmatch(card.note_id):
                    self.links[card.note_id] = (monotonic() + 600, card.xsec_token)
                    self.links.move_to_end(card.note_id)
            while len(self.links) > 256:
                self.links.popitem(last=False)
        return cards

    def lookup(self, note_id):
        with self.lock:
            expiry, token = self.links.get(note_id, (0, None))
            if expiry <= monotonic():
                self.links.pop(note_id, None)
                return None
        query = urlencode({"xsec_token": token, "xsec_source": "pc_search"})
        return f"{SITE}/explore/{note_id}?{query}"


def resolve(client, note_id, keywords):
    if not NOTE_ID.fullmatch(note_id):
        raise ValueError("Invalid note ID")
    source = client.source
    link = source.lookup(note_id)
    if link:
        return link
    # The same browser and update lock are used by normal ACPs searches.
    with client._session():
        for term in dict.fromkeys(keywords):
            if term:
                source.search(term)
                link = source.lookup(note_id)
                if link:
                    return link
    return None


def browser_error(exc):
    return {
        "LoginRequired": "请在聊天中重新发起实习检索，扫码登录后再试。",
        "VerificationRequired": "小红书要求人工验证，请在普通浏览器按平台提示处理。",
        "Timeout": "正在检索，请稍后再试。",
        "Disabled": "实习抓手已关闭。",
    }.get(str(exc), "无法连接采集浏览器，请检查 Chrome 是否已安装。")


def handle_browser_requests(pipe, client):
    from internship_catcher.service import ensure_service
    from filelock import FileLock
    while True:
        try:
            action, args = pipe.recv()
        except EOFError:
            return
        try:
            if action == "open":
                result = resolve(client, *args)
            else:
                ensure_service(client.settings)
                with FileLock(client.settings.state_dir / "update.lock", timeout=0):
                    logged_in = client.source.check_login(refresh=action == "login")
                    result = {"logged_in": logged_in}
                    if not logged_in and action == "login":
                        result["qr"] = client.source.login_qr()
            pipe.send((result, None))
        except Exception as exc:
            pipe.send((None, type(exc).__name__))


def require_local():
    expected = request.host_url.rstrip("/") if os.getenv("FLOW_WEB_DIST") else (
        "http://localhost:" + os.getenv("FLOW_WEB_PORT", "5173"))
    if request.headers.get("Origin") != expected or not enabled() or demo():
        abort(403)
    request.max_content_length = 4096


def login():
    require_local()
    try:
        return jsonify(runtime.browser("status" if request.path.endswith("/status") else "login"))
    except Exception as exc:
        return jsonify(error=browser_error(exc)), 503


def open_note():
    require_local()
    note_id = request.form.get("id", "")
    if not NOTE_ID.fullmatch(note_id):
        abort(400)
    title, query = (request.form.get(k, "").strip()[:80] for k in ("title", "query"))
    try:
        link = runtime.browser("open", note_id, (query, title))
        if link:
            return redirect(link, 303)
        message = "搜索结果中没有相同 ID 的笔记。原帖可能已删除、转为私密或不再出现在搜索中。"
    except Exception as exc:
        message = browser_error(exc)
    return render_template_string("""
        <!doctype html><html lang="zh-CN"><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>查看原帖 · FlowCalendar</title>
        <style>body{font:16px/1.7 system-ui;max-width:32em;margin:12vh auto;padding:24px}
        h1{font-size:22px}a{color:#186950}</style>
        <main><h1>{{ title or '暂时无法打开原帖' }}</h1><p>{{ message }}</p>
        {% if search %}<a href="{{ search }}" rel="noreferrer">去小红书按标题查找 ↗</a>{% endif %}
        </main></html>""", title=title, message=message,
        search=SITE + "/search_result?" + urlencode({"keyword": title}) if title else None)

def linked_client():
    client = InternshipClient()
    client.source = LinkedSource(client.settings.xhs_base_url)
    return client
