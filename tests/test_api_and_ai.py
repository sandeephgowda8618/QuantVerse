import pytest
from fastapi.testclient import TestClient

from quantverse.ai import ask, ollama
from quantverse.api.app import app

FACTS = {"F1": ask.Fact(text="SPY fell 10.94%, 6.1 times a normal day.", evidence=["p"], finding="moves.total"),
         "D1": ask.Fact(text="[published 15 March 2020] Fed statement.", evidence=["fomc"], finding=None)}


@pytest.fixture(scope="module")
def api():
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("path", ["day/SPY", "options/SPY", "moves/spy", "gaps/IWM", "risk/QQQ", "moves/SPY/recent"])
def test_services_answer(api, path):
    r = api.get(f"/v1/{path}", params={"day": "2020-03-16"})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("path, status", [
    ("risk/ZZZZ", 404), ("risk/SPY?day=2030-01-01", 404), ("risk/SPY?day=soon", 422), ("events/none", 404),
    ("options/XLK?day=2020-03-16", 404)])
def test_problems_have_a_clear_status_and_reason(api, path, status):
    r = api.get(f"/v1/{path}")
    assert r.status_code == status
    assert r.json().get("reason") or r.json().get("detail")


def test_out_of_range_offers_a_date(api):
    assert api.get("/v1/risk/SPY?day=2030-01-01").json()["nearest_date"] == "2020-06-30"


def test_system_endpoints(api):
    assert api.get("/v1/health").json() == {"database": True, "ai": {"running": False, "llm": False, "embeddings": False}}
    assert api.get("/v1/coverage").json()["prices"] > 3000
    assert len(api.get("/v1/assets").json()) == 50


def test_search_never_returns_later_documents(api):
    hits = api.get("/v1/search", params={"q": "federal funds rate emergency coronavirus", "day": "2020-03-04"}).json()
    assert hits and all(h["at"] < "2020-03-04T21:00:01" for h in hits)
    assert "03 March 2020" in hits[0]["title"]


def test_ask_without_a_model_gives_measured_findings(api):
    r = api.post("/v1/ask", json={"question": "Why did SPY fall?", "day": "2020-03-16"}).json()
    assert r["mode"] == "summary" and "not reachable" in r["note"]
    assert "fell 10.9" in r["sentences"][0]["text"]


def test_ask_declines_to_advise(api):
    r = api.post("/v1/ask", json={"question": "Should I buy SPY?", "day": "2020-03-16"}).json()
    assert r["note"].startswith("QuantVerse does not give buy or sell advice")


def test_ask_needs_a_covered_company(api):
    assert api.post("/v1/ask", json={"question": "What is happening today?"}).status_code == 404


def model(monkeypatch, *replies):
    left = list(replies)
    monkeypatch.setattr(ollama, "chat", lambda *a, **k: {"sentences": left.pop(0)})
    return left


def test_ask_retries_then_drops_made_up_numbers(api, monkeypatch):
    good, bad = {"text": "SPY fell 10.94%.", "cites": ["F1"]}, {"text": "It fell 55.5%.", "cites": ["F1"]}
    left = model(monkeypatch, [good, bad], [good, bad])
    r = api.post("/v1/ask", json={"question": "Why did SPY fall?", "day": "2020-03-16"}).json()
    assert (r["mode"], r["rejected"], left) == ("ai", 2, [])
    assert [s["text"] for s in r["sentences"]] == ["SPY fell 10.94%."]


@pytest.mark.parametrize("text, cites, ok", [
    ("SPY fell 10.94%.", ["F1"], True), ("SPY fell 11%.", ["F1"], False), ("SPY fell 10.94%.", ["D1"], False),
    ("SPY fell.", ["F9"], False), ("SPY fell.", [], False), ("You should sell SPY.", ["F1"], False),
    ("As F1 shows, SPY fell.", ["F1"], False)])
def test_sentence_check(text, cites, ok):
    assert (ask.check_sentence(text, cites, FACTS) is None) is ok


@pytest.mark.parametrize("question, ticker", [
    ("Why did Nvidia jump?", "NVDA"), ("is QQQ risky", "QQQ"), ("What happened to McDonald's", "MCD"),
    ("How will the S&P open?", "SPY"), ("Did home sales matter?", None), ("general mood", None)])
def test_finding_the_ticker(question, ticker):
    assert ask.find_ticker(question) == ticker
