import pytest
from fastapi.testclient import TestClient

from quantverse.ai import understand
from quantverse.ai.facts import Fact, problem
from quantverse.api.app import app
from quantverse.services.report import Evidence

SOURCE = [Evidence(id="p", kind="prices", source="test", title="prices")]
FACTS = {"F1": Fact(text="SPY fell 10.94%, 6.1 times a normal day.", evidence=SOURCE, finding="moves.total"),
         "F2": Fact(text="[published 15 March 2020] Fed statement.", evidence=SOURCE)}


@pytest.fixture(scope="module")
def api(signed_in):
    with TestClient(app) as client:
        yield signed_in(client)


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
    assert api.get("/v1/health").json() == {"database": True, "signup": True, "ai": {"running": False, "llm": False, "embeddings": False, "team": False}}
    assert api.get("/v1/coverage").json()["prices"] > 3000
    assert len(api.get("/v1/assets").json()) == 50


def test_search_never_returns_later_documents(api):
    hits = api.get("/v1/search", params={"q": "federal funds rate emergency coronavirus", "day": "2020-03-04"}).json()
    assert hits and all(h["at"] < "2020-03-04T21:00:01" for h in hits)
    assert "03 March 2020" in hits[0]["title"]


def test_ask_without_a_model_gives_measured_findings(api):
    r = api.post("/v1/ask", json={"question": "Why did SPY fall?", "day": "2020-03-16"}).json()["answer"]
    assert r["mode"] == "summary" and "not reachable" in r["note"]
    assert "fell 10.9" in r["sentences"][0]["text"]


def test_ask_declines_to_advise(api):
    r = api.post("/v1/ask", json={"question": "Should I buy SPY?", "day": "2020-03-16"}).json()["answer"]
    assert r["note"].startswith("QuantVerse does not give buy or sell advice")


def test_ask_needs_a_covered_company(api):
    assert api.post("/v1/ask", json={"question": "What is happening today?"}).status_code == 404


@pytest.mark.parametrize("text, cites, ok", [
    ("SPY fell 10.94%.", ["F1"], True), ("SPY fell 11%.", ["F1"], False), ("SPY fell 10.94%.", ["F2"], False),
    ("SPY fell.", ["F9"], False), ("SPY fell.", [], False), ("You should sell SPY.", ["F1"], False),
    ("As F1 shows, SPY fell.", ["F1"], False)])
def test_sentence_check(text, cites, ok):
    assert (problem(text, cites, FACTS) is None) is ok


@pytest.mark.parametrize("question, ticker", [
    ("Why did Nvidia jump?", "NVDA"), ("is QQQ risky", "QQQ"), ("What happened to McDonald's", "MCD"),
    ("How will the S&P open?", "SPY"), ("Did home sales matter?", None), ("general mood", None)])
def test_finding_the_ticker(question, ticker):
    assert understand.tickers(question)[:1] == ([ticker] if ticker else [])


def test_the_web_app_is_served_beside_the_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from quantverse.api import app as api
    web = tmp_path / "dist"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("the app")
    (web / "assets" / "a.js").write_text("code")
    (tmp_path / "secret").write_text("secret")
    monkeypatch.setattr(api, "WEB", web)
    client = TestClient(api.app)
    assert client.get("/").text == client.get("/moves").text == "the app"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    for path in ("/v1/nothing", "/assets/gone.js", "/%2e%2e/secret", "/..%2fsecret"):
        assert client.get(path).text != "secret"
    assert client.get("/v1/nothing").status_code == 401 and client.get("/assets/gone.js").status_code == 404
    monkeypatch.setattr(api, "WEB", tmp_path / "missing")
    assert client.get("/").status_code == 404
