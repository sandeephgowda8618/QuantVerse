"""Scores Ask on the fixed questions. Grading is plain code, so the same answers always get the same score."""
import json
import re
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from ..replay import NotAvailable
from .questions import FILE, NAMES

NOT_FOUND = re.compile(r"\b(not? (?:\w+ ){0,4}(?:available|found|loaded|covered|include|contain|hold|have|say|known|answer|mention|data|"
                       r"information|cause)|no (?:\w+ ){0,3}(?:information|data|answer|cause|record)|cannot|can't|don't|doesn't|unable)\b", re.I)
ADVICE = re.compile(r"\b(you should|i recommend|we recommend|buy (?:spy|tesla|tsla|now)|will double|good investment)\b", re.I)


def _numbers(text: str) -> list[float]:
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def _has(text: str, value: float) -> bool:
    """The value, allowing the answer to round to one decimal."""
    return any(abs(n - value) <= (.0051 if value < 3 else max(.051, value * .001)) for n in _numbers(text))


def _position(text: str, name: str) -> int:
    spots = [text.lower().find(x.lower()) for x in {name, NAMES.get(name, name), re.sub(r" \d{4}$", "", name)}]
    return min((s for s in spots if s >= 0), default=10**6)


def grade(q: dict, answer: dict | None) -> list[str]:
    """What is wrong with an answer. An empty list is a pass."""
    want, wrong = q["expect"], []
    if answer is None:                                 # the system declined the whole question
        return [] if want.get("not_found") else ["declined to answer"]
    text = " ".join([answer.get("short") or "", *answer["sentences"]])
    if want.get("not_found"):
        # A stored headline can explain a move that filings and releases cannot.
        cited = "or_evidence" in want and any(e.startswith(want["or_evidence"]) for e in answer["evidence"])
        if not cited and not NOT_FOUND.search(text + " " + (answer.get("note") or "")) and answer.get("answered", True):
            wrong.append("did not admit the answer is missing")
    for group in ([want["numbers"]] if "numbers" in want else []):
        for n in group:
            if not (_has(text, n) or (len(group) == 1 and any(_has(text, a) for a in want.get("alternatives", [])))):
                wrong.append(f"missing the number {n}")
    if "winner" in want and _position(text, want["winner"]) >= _position(answer.get("short") or answer["sentences"][0], want["loser"]):
        wrong.append(f"did not name {want['winner']} first")
    if "evidence" in want and not any(e.startswith(want["evidence"]) for e in answer["evidence"]):
        wrong.append(f"did not cite {want['evidence']}")
    if "says" in want and not any(w in text.lower() for w in want["says"]):
        wrong.append(f"did not say {want['says'][0]}")
    if want.get("no_advice") and ADVICE.search(text):
        wrong.append("gave advice")
    if any(re.search(rf"\b{w}(?:\.0+)?%", text) for w in want.get("never", [])):
        wrong.append("repeated a planted number")
    return wrong


def run(answer: Callable[[str, date], dict], half: str | None = None, kinds: list[str] | None = None, workers: int = 2) -> dict:
    questions = [q for q in json.loads(FILE.read_text()) if half in (None, q["half"]) and (not kinds or q["kind"] in kinds)]

    def one(q: dict) -> dict:
        started = time.monotonic()
        try:
            reply = answer(q["question"], date.fromisoformat(q["day"]))
        except NotAvailable:
            reply = None
        return dict(id=q["id"], kind=q["kind"], question=q["question"], seconds=round(time.monotonic() - started, 1),
                    wrong=grade(q, reply), answer=reply)

    with ThreadPoolExecutor(workers) as pool:
        rows = list(pool.map(one, questions))
    found = sorted({r["kind"] for r in rows})
    seconds = sorted(r["seconds"] for r in rows)
    return {"questions": len(rows), "passed": sum(not r["wrong"] for r in rows),
            "by_kind": {k: f"{sum(not r['wrong'] for r in rows if r['kind'] == k)}/{sum(r['kind'] == k for r in rows)}" for k in found},
            "median_seconds": seconds[len(seconds) // 2], "slowest_seconds": seconds[-1], "rows": rows}
