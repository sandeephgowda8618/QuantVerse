import re
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from quantverse import accounts, db
from quantverse.api.accounts import COOKIE, PUBLIC
from quantverse.api.app import app
from quantverse.config import settings

GOOD = "correct horse"


@pytest.fixture
def visitor():
    return TestClient(app)


@pytest.fixture
def member(visitor, signed_in):
    return signed_in(visitor)


def sign_in(email, password=GOOD):
    client = TestClient(app)
    return client, client.post("/v1/auth/login", json={"email": email, "password": password})


def test_nothing_but_the_public_list_answers_a_stranger(visitor):
    calls = [(m, re.sub(r"{\w+}", str(uuid4()), path)) for path, item in app.openapi()["paths"].items() for m in item if path not in PUBLIC]
    assert len(calls) > 20
    for method, path in calls:
        assert visitor.request(method, path).status_code == 401, (method, path)
    assert visitor.get("/v1/health").status_code == 200
    visitor.cookies.set(COOKIE, "made-up")
    assert visitor.get("/v1/me").status_code == 401


def test_sign_up_in_out(visitor):
    email = f"{uuid4().hex}@Example.com"
    r = visitor.post("/v1/auth/signup", json={"email": f" {email} ", "name": " Ada  L ", "password": GOOD})
    assert r.json()["name"] == "Ada L" and r.json()["email"] == email.lower() and "password" not in r.json()
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    stored = db.query("SELECT u.password, s.token FROM users u JOIN sessions s ON s.user_id = u.id WHERE email = %s", (email.lower(),))[0]
    assert GOOD not in stored["password"] and bytes(stored["token"]) != visitor.cookies[COOKIE].encode()
    old = visitor.cookies[COOKIE]
    assert visitor.get("/v1/me").status_code == 200 and visitor.post("/v1/auth/logout").status_code == 204
    visitor.cookies.set(COOKIE, old)
    assert visitor.get("/v1/me").status_code == 401                     # ended on the server, not just forgotten here
    assert sign_in(email.upper())[1].status_code == 200
    assert visitor.post("/v1/auth/signup", json={"email": email, "name": "B", "password": GOOD}).status_code == 409


@pytest.mark.parametrize("email, name, password", [("nope", "A", GOOD), ("a@b", "A", GOOD), ("a@b.co", " ", GOOD), ("a@b.co", "A", "short"),
                                                   ("a@b.co", "A", "aaaaaaaaaaaa"), ("longname@b.co", "A", "longname@b.co")])
def test_bad_sign_ups_say_why(visitor, email, name, password):
    r = visitor.post("/v1/auth/signup", json={"email": email, "name": name, "password": password})
    assert r.status_code == 400 and r.json()["reason"]


def test_sign_up_can_be_closed(visitor, monkeypatch):
    monkeypatch.setattr(settings, "allow_signup", False)
    assert visitor.post("/v1/auth/signup", json={"email": "x@y.co", "name": "A", "password": GOOD}).status_code == 403
    assert visitor.get("/v1/health").json()["signup"] is False


def test_guessing_is_slowed_and_does_not_reveal_who_exists(member):
    email = member.get("/v1/me").json()["email"]
    known, unknown = sign_in(email, "wrong password")[1], sign_in("nobody@example.com", "wrong password")[1]
    assert known.status_code == unknown.status_code == 401 and known.json() == unknown.json()
    for _ in range(accounts.TRIES - 1):
        sign_in(email, "wrong password")
    assert sign_in(email)[1].status_code == 429
    db.execute("UPDATE sign_in_failures SET at = now() - interval '16 minutes'")
    assert sign_in(email)[1].status_code == 200


def test_expired_sessions_end(member):
    db.execute("UPDATE sessions SET expires_at = now() WHERE user_id = %s", (member.get("/v1/me").json()["id"],))
    assert member.get("/v1/me").status_code == 401


def test_other_sites_cannot_act_for_you(member):
    body = {"name": "Mallory", "email": member.get("/v1/me").json()["email"]}
    assert member.put("/v1/me", json=body, headers={"origin": "https://evil.example"}).status_code == 403
    assert member.put("/v1/me", json=body, headers={"origin": "http://testserver"}).status_code == 200


def test_email_and_password_changes_need_the_password(member):
    me = member.get("/v1/me").json()
    other, _ = sign_in(me["email"])
    new = f"{uuid4().hex}@example.com"
    assert member.put("/v1/me", json={"name": "New", "email": new}).status_code == 403
    assert member.put("/v1/me", json={"name": "New", "email": new, "password": GOOD}).json()["email"] == new
    assert len(member.get("/v1/me/sessions").json()) == 2 and member.get("/v1/me/sessions").json()[0]["current"]
    assert member.post("/v1/me/password", json={"current": "wrong", "new": "battery staple"}).status_code == 403
    assert member.post("/v1/me/password", json={"current": GOOD, "new": "battery staple"}).status_code == 204
    assert member.get("/v1/me").status_code == 200 and other.get("/v1/me").status_code == 401
    assert sign_in(new)[1].status_code == 401 and sign_in(new, "battery staple")[1].status_code == 200
    accounts.reset(new, "a third password")
    assert member.get("/v1/me").status_code == 401 and sign_in(new, "a third password")[1].status_code == 200


def test_settings_are_kept_and_checked(member):
    mine = {"start_page": "risk", "watchlist": ["nvda", "SPY", "NVDA"], "chart_days": 90, "candles": "blue-orange", "full_team": True}
    assert member.put("/v1/me/settings", json=mine).status_code == 200
    assert member.get("/v1/me").json()["settings"] == mine | {"watchlist": ["NVDA", "SPY"]}
    for bad in ({"watchlist": ["ZZZ"]}, {"watchlist": []}, {"chart_days": 7}, {"start_page": "https://evil.example"}):
        assert member.put("/v1/me/settings", json=mine | bad).status_code == 422


def test_questions_belong_to_whoever_asked(member, signed_in):
    asked = member.post("/v1/ask", json={"question": "Why did SPY fall on 16 March 2020?", "day": "2020-03-16"}).json()
    path, stranger = f"/v1/conversations/{asked['conversation']}", signed_in(TestClient(app))
    follow = {"question": "And QQQ?", "conversation": asked["conversation"]}
    assert member.get(path).status_code == 200 and member.get("/v1/me/conversations").json()[0]["questions"] == 1
    assert stranger.get(path).status_code == stranger.delete(path).status_code == stranger.post("/v1/ask", json=follow).status_code == 404
    assert stranger.post("/v1/ask/stream", json=follow).status_code == 404 and stranger.get("/v1/me/conversations").json() == []
    assert member.delete(path).status_code == 204 and member.get(path).status_code == 404


def test_deleting_an_account_takes_everything_with_it(member):
    me = member.get("/v1/me").json()
    member.post("/v1/ask", json={"question": "Why did SPY fall on 16 March 2020?", "day": "2020-03-16"})
    assert member.post("/v1/me/delete", json={"password": "wrong"}).status_code == 403
    assert member.post("/v1/me/delete", json={"password": GOOD}).status_code == 204
    left = db.query("SELECT (SELECT count(*) FROM users WHERE id = %(u)s) + (SELECT count(*) FROM sessions WHERE user_id = %(u)s) "
                    "+ (SELECT count(*) FROM answers WHERE user_id = %(u)s) AS n", {"u": me["id"]})
    assert left[0]["n"] == 0 and sign_in(me["email"])[1].status_code == 401
