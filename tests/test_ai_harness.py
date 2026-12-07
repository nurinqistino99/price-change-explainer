"""The AI answer is checked against the data and falls back safely. No real AI call."""
import json

import pytest

import explain as ex


@pytest.fixture(scope="module")
def payload():
    return ex.build_payload("200001", 5)


@pytest.fixture()
def run_main(monkeypatch, tmp_path, capsys):
    """Run explain.py's main() with a fake AI and a temporary log file."""
    log = tmp_path / "run_log.jsonl"
    monkeypatch.setattr(ex, "LOG_FILE", str(log))
    monkeypatch.setattr("sys.argv", ["explain.py", "200001"])

    def run(fake_llm):
        monkeypatch.setattr(ex, "call_llm", fake_llm)
        ex.main()
        return capsys.readouterr().out, log.read_text(encoding="utf-8")
    return run


def test_invented_numbers_and_rows_are_caught(payload):
    assert ex.check_numbers("Costs rose 13.02% overall", payload) == ["13.02"]
    assert ex.check_citations("labour [R1] and [R999]", payload) == ["R999"]
    assert ex.check_citations("labour [R1]", payload) == []


def test_item_without_reason_says_so(payload):
    text = ex.fallback_text(payload)
    assert "100012 COPPER HEATING COIL 1500W" in text and "No reason recorded" in text


def test_good_ai_answer_is_shown(run_main):
    out, _ = run_main(lambda s, p: ("Labour costs rose [R1].", {"prompt_tokens": 10, "completion_tokens": 5}))
    assert "Summary by theme (AI)" in out and "[ok," in out


def test_answer_with_made_up_number_is_rejected(run_main):
    out, _ = run_main(lambda s, p: ("Prices rose 42.42% because of labour [R1].", {}))
    assert "AI summary rejected" in out and "42.42" in out
    assert "100018 AIR FRYER BASKET" in out  # the comparison is still complete


def test_answer_citing_unknown_row_is_rejected(run_main):
    out, _ = run_main(lambda s, p: ("Labour [R999].", {}))
    assert "AI summary rejected" in out and "R999" in out


def test_ai_down_still_gives_comparison_and_raw_reasons(run_main):
    def down(s, p):
        raise RuntimeError("HTTP 503: overloaded")
    out, _ = run_main(down)
    assert "AI unavailable" in out and "'labour cost'" in out and "[error," in out


def test_every_run_is_logged_without_the_key(run_main):
    _, log = run_main(lambda s, p: ("Labour [R1].", {"prompt_tokens": 10}))
    entry = json.loads(log.splitlines()[-1])
    assert {"product", "model", "status", "seconds", "tokens", "input", "output"} <= set(entry)
    assert "test-key-not-real" not in log


def test_prompt_treats_supplier_text_as_untrusted():
    prompt = open(ex.PROMPT_FILE, encoding="utf-8").read()
    assert "untrusted" in prompt