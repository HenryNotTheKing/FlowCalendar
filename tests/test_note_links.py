"""The real navigation URL is only sent as a redirect, never in the report."""

from contextlib import nullcontext
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/backend"))
from flask import Flask
from internships import internships
from internship_catcher import VerificationRequired
import note_links as links
from internship_catcher.models import NoteCandidate

TARGET = "ab" * 12
OTHER = "cd" * 12
ORIGIN = "http://localhost:5173"


def card(note_id, token):
    return NoteCandidate(note_id=note_id, title="同名实习", xsec_token=token,
                         source_url="https://example.org/untrusted")


@pytest.fixture
def local(monkeypatch):
    search = Mock()
    monkeypatch.setattr(links.XiaohongshuClient, "search", search)
    source = links.LinkedSource("http://127.0.0.1:18061")
    client = SimpleNamespace(source=source, _session=Mock(side_effect=nullcontext))
    def browser_action(action, *args):
        try:
            return links.resolve(client, *args)
        except VerificationRequired as exc:
            raise RuntimeError("VerificationRequired") from exc

    monkeypatch.setattr(links.runtime, "browser", browser_action)
    monkeypatch.setattr(links, "enabled", lambda: True)
    app = Flask(__name__)
    app.register_blueprint(internships)
    browser = app.test_client()

    def click(note_id=TARGET, origin=ORIGIN):
        return browser.post("/api/internships/open", base_url="http://127.0.0.1:18062", headers={"Origin": origin},
                            data={"id": note_id, "query": "研究实习", "title": "同名实习"})

    return client, search, click


def test_recent_card_uses_exact_id_and_encodes_parameters(local):
    client, search, click = local
    search.return_value = [card(OTHER, "other"), card(TARGET, "a+&b=")]
    client.source.search("研究实习")
    response = click()
    client._session.assert_not_called()
    assert response.status_code == 303
    url = urlsplit(response.location)
    assert (url.scheme, url.netloc, url.path) == ("https", "www.xiaohongshu.com", "/explore/" + TARGET)
    assert parse_qs(url.query) == {"xsec_token": ["a+&b="], "xsec_source": ["pc_search"]}
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_stale_link_uses_query_then_title(local, monkeypatch):
    client, search, click = local
    now = Mock(return_value=100)
    monkeypatch.setattr(links, "monotonic", now)
    search.side_effect = [[card(TARGET, "old")], [card(OTHER, "wrong")], [card(TARGET, "fresh")]]
    client.source.search("原始查询")
    now.return_value = 800
    assert "xsec_token=fresh" in click().location
    assert [c.args[0] for c in search.call_args_list] == ["原始查询", "研究实习", "同名实习"]


def test_no_redirect_on_missing_or_unsigned_card(local):
    _, search, click = local
    search.return_value = [card(OTHER, "other"), card(TARGET, "")]
    response = click()
    assert not response.location and "没有相同 ID" in response.text
    assert "xsec_token" not in response.text


def test_cross_origin_or_invalid_id_rejected_before_search(local):
    _, search, click = local
    assert click(origin="https://example.org").status_code == 403
    assert click(note_id="../explore/" + TARGET).status_code == 400
    search.assert_not_called()


def test_verification_stops_immediately(local):
    _, search, click = local
    search.side_effect = VerificationRequired("private error")
    response = click()
    assert "人工验证" in response.text and "private error" not in response.text
    assert not response.location and search.call_count == 1
