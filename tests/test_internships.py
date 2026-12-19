"""Contract tests for the calendar side of the internship workflow."""

import json
from pathlib import Path
import sys

import pytest
from flask import Flask

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/backend"))
import Agent
from extension import db
import internships as integration
from internship_catcher import CollectionRequest, CollectionResult, SearchRequest
from internship_catcher.acps import leader
from internship_catcher.models import beijing_now
from models import Content, Document, Project, TodoTask, TodoProject


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr("flaskAPI._LLM_CONFIG_PATH", tmp_path / "settings.json")
    monkeypatch.setattr(integration.runtime, "endpoint", lambda: (tmp_path, 12345))
    async def delegate(criteria, *, progress, **kwargs):
        progress("ADP internship.collect → https://127.0.0.1/aip")
        if "验证" in criteria.queries[0]:
            raise RuntimeError("VerificationRequired")
        progress("AIP demo completed")
        notes = [] if "空结果" in criteria.queries[0] else [dict(
            note_id="n1", source_url="https://www.xiaohongshu.com/explore/id?token=private",
            title="<script>title</script>", text="实习 <img src=x>\n投递", published_at=None,
            checked_at=beijing_now(), has_images=True,
        )]
        return CollectionResult(queries=criteria.queries, details_used=1, notes=notes, warnings=["核实 & 确认"])

    monkeypatch.setattr(leader, "delegate", delegate)
    integration.workflow.cache_clear()
    integration._previews.clear()
    app = Flask(__name__)
    app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite://")
    db.init_app(app)
    app.register_blueprint(integration.internships)
    from flaskAPI import LlmConfigAPI
    app.add_url_rule("/api/llm_config", view_func=LlmConfigAPI.as_view("settings"))
    Agent.create_app(app)
    with app.app_context():
        db.create_all()
        db.session.add(TodoProject(id="daily_todos", name="每日待办"))
        db.session.commit()
        yield app.test_client()
        db.session.remove()
        db.drop_all()
    integration.workflow.cache_clear()
    integration._previews.clear()


def chat(client, message):
    response = client.post("/api/chat", json={"thread_id": "test", "message": message})
    assert response.mimetype == "application/x-ndjson"
    return [json.loads(line) for line in response.data.splitlines()]


def test_routes_and_criteria():
    for text in ("提醒我找实习", "不要搜索实习", "查找已保存的实习", "明天参加实习招聘会", "找个时间开会"):
        assert not integration.is_internship_request(text)
    text = "帮我找近两周北京的大模型实习"
    assert integration.is_internship_request(text)
    raw = integration.parse_request(text)
    assert isinstance(raw, CollectionRequest) and raw.days == 14 and raw.queries == ["北京 大模型 实习"]
    screened = integration.parse_request("/实习精筛 北京 大模型实习，优先发论文")
    assert isinstance(screened, SearchRequest) and screened.locations == ["北京"]
    assert screened.preferences == ["发论文"]


def test_explicit_idempotent_actions(client):
    events = chat(client, "/实习 上海 后端")
    assert events[0]["type"] == "progress" and events[-1]["type"] == "internships"
    report = events[-1]["data"]
    assert not report["reviewed"] and report["items"][0]["date"] == "日期待核实"
    assert not Document.query.count() and not TodoTask.query.count()
    base = "/api/internships/" + report["id"]
    assert client.post(base + "/todo/1").status_code == 404
    for _ in range(2):
        assert client.post(base + "/save").status_code == 200
        assert client.post(base + "/todo/0").status_code == 200
    assert Project.query.one().documents == [Document.query.one().id]
    assert TodoTask.query.one().project_id == "daily_todos"
    html = Content.query.one().content
    assert "<script>" not in html and "<img" not in html and "private" not in html
    assert "&lt;img" in html and "核实 &amp; 确认" in html
    assert 'href="https://www.xiaohongshu.com/explore/id"' in html


def test_empty_and_expired(client):
    report = chat(client, "/实习 空结果")[-1]["data"]
    assert not report["items"]
    assert client.post("/api/internships/" + report["id"] + "/save").status_code == 404
    assert client.post("/api/internships/missing/todo/0").status_code == 404


def test_errors_and_links(client):
    assert "人工验证" in chat(client, "/实习 验证")[-1]["message"]
    assert "365" in chat(client, "/实习 近400天 杭州")[-1]["message"]
    for url in ("javascript:alert(1)", "https://www.xiaohongshu.com.evil.test/abc", "https://["):
        assert not integration.source_link(url)


def test_legacy_settings_and_disable(client, monkeypatch):
    from flaskAPI import _LLM_CONFIG_PATH
    path = "/api/llm_config"
    old = {"deepseek": {"base_url": "https://example.org", "api_key": "test-value"}}
    _LLM_CONFIG_PATH.write_text(json.dumps(old))
    assert client.get(path).json["internships_enabled"] is True
    assert client.post(path, json={"internships_enabled": "false"}).status_code == 400
    assert client.post(path, json={"internships_enabled": False}).status_code == 200
    assert json.loads(_LLM_CONFIG_PATH.read_text())["deepseek"] == old["deepseek"]
    assert client.post(path, json={"deepseek": {"base_url": "https://example.org"}}).status_code == 200
    assert client.get(path).json["internships_enabled"] is False
    monkeypatch.setattr(integration.runtime, "endpoint", lambda: pytest.fail("started while disabled"))
    assert "已关闭" in chat(client, "/实习 北京")[-1]["message"]


def test_login_event(client, monkeypatch):
    async def logged_out(*args, **kwargs):
        raise RuntimeError("LoginRequired")

    monkeypatch.setattr(leader, "delegate", logged_out)
    integration.workflow.cache_clear()
    assert chat(client, "/实习 上海")[-1] == {"type": "login_required"}
