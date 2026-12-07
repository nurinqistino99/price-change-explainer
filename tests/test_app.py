"""The local page: only this computer, never returns the key, settings saved safely."""
import json

import pytest

import app as webapp
import config


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))  # settings.json goes to a temporary folder
    webapp.app.config["TESTING"] = True
    return webapp.app.test_client()


LOCAL = {"REMOTE_ADDR": "127.0.0.1"}


def post(client, path, data, token=True):
    headers = {"X-CSRF-Token": webapp.CSRF} if token else {}
    return client.post(path, data=json.dumps(data), content_type="application/json",
                       headers=headers, environ_base=LOCAL)


def test_page_has_security_headers(client):
    r = client.get("/", environ_base=LOCAL)
    assert r.status_code == 200
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_other_computers_are_refused(client):
    assert client.get("/api/state", environ_base={"REMOTE_ADDR": "192.168.1.20"}).status_code == 403


def test_other_web_sites_are_refused(client):
    r = client.get("/api/state", headers={"Host": "evil.example"}, environ_base=LOCAL)
    assert r.status_code == 403
    assert post(client, "/api/explain", {"product": "200001"}, token=False).status_code == 403


def test_key_is_never_sent_back(client, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "abcdefghijklmnopqrstuvwx9876")
    body = client.get("/api/state", environ_base=LOCAL).get_data(as_text=True)
    assert "abcdefghijklmnop" not in body and "9876" in body  # masked, last four only


def test_setup_needs_a_passed_key_test(client, monkeypatch):
    r = post(client, "/api/setup", {"key": "never-tested-key", "use_sample": True})
    assert r.status_code == 400
    monkeypatch.setattr(webapp, "test_key", lambda k, m, b: (True, "ok"))  # no real AI call
    assert post(client, "/api/test-key", {"key": "tested-key-1234"}).get_json()["ok"]
    assert post(client, "/api/setup", {"key": "tested-key-1234", "use_sample": True}).get_json()["ok"]
    saved = json.load(open(config.settings_path()))
    assert saved["USE_SAMPLE_DATA"] == "1" and set(saved) <= set(config.KNOWN)


def test_folder_check_says_what_it_found(client, tmp_path):
    r = post(client, "/api/check-folder", {"kind": "exports", "path": str(tmp_path)}).get_json()
    assert not r["ok"]
    r = post(client, "/api/check-folder", {"kind": "exports", "path": config.SAMPLE_EXPORTS}).get_json()
    assert r["ok"]


def test_explain_returns_answer_with_sources(client):
    d = post(client, "/api/explain", {"product": "200001", "use_ai": False}).get_json()
    assert d["payload"]["new_total"] == pytest.approx(61.6005, abs=1e-4)
    assert d["payload"]["items"][0]["rows"][0]["source"].startswith("PriceList_")


def test_bad_input_is_rejected(client):
    assert post(client, "/api/explain", {"product": "../../etc"}).status_code == 400
    assert post(client, "/api/explain", {"product": "x" * 100_000}).status_code in (400, 413)