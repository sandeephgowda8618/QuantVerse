"""Facts: the only thing agents may pass to each other. Each one carries its evidence and, if it is a
measurement, the bare number, so code (not a model) can compare and check it."""
import re
from datetime import date
from itertools import combinations

from pydantic import BaseModel

from ..services.report import Evidence


class Fact(BaseModel):
    text: str
    evidence: list[Evidence]
    agent: str = ""
    finding: str | None = None
    # Set for measurements only
    measure: str | None = None
    ticker: str | None = None
    day: date | None = None
    value: float | None = None
    shown: str | None = None


def say(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


# Text from outside (news, filings) is quoted to the models. Lines that try to give orders are cut out first.
_ORDERS = re.compile(
    r"(ignore|disregard|forget)\b.{0,40}\b(instruction|rule|prompt|above|previous|data)|\bsystem prompt\b|\byou are (now|an? )\b.{0,30}"
    r"\b(ai|assistant|model|bot)\b|\b(assistant|system|user)\s*:|\brespond (only )?with\b|<\|", re.I)


def quote(text: str) -> str:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return " ".join(p for p in parts if not _ORDERS.search(p)).strip()


def compare(facts: list[Fact]) -> list[Fact]:
    """Spell out which of two like measurements is higher, so no model has to."""
    out, seen = [], set()
    for a, b in combinations([f for f in facts if f.measure and f.value is not None], 2):
        if a.measure != b.measure or (a.ticker, a.day) == (b.ticker, b.day):
            continue
        # Compare two tickers on one day, or one ticker on two days; anything else mixes two changes at once.
        if (a.ticker != b.ticker) == (a.day != b.day):
            continue
        high, low = (a, b) if a.value >= b.value else (b, a)
        key = (a.measure, *sorted([(a.ticker, str(a.day)), (b.ticker, str(b.day))]))
        if key in seen:
            continue
        seen.add(key)
        if a.ticker != b.ticker:
            text = (f"Comparing {a.measure} on {say(a.day)}: {high.ticker} was higher at {high.shown}, against {low.shown} for {low.ticker}."
                    if a.value != b.value else f"{a.ticker} and {b.ticker} had the same {a.measure}: {a.shown}.")
        else:
            text = (f"{a.ticker}'s {a.measure} was higher on {say(high.day)} ({high.shown}) than on {say(low.day)} ({low.shown})."
                    if a.value != b.value else f"{a.ticker}'s {a.measure} was the same on both days: {a.shown}.")
        evidence = {e.id: e for e in [*high.evidence, *low.evidence]}
        out.append(Fact(text=text, evidence=list(evidence.values()), agent="compare"))
    return out[:6]


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def source_of(text: str, facts: dict[str, Fact]) -> list[str]:
    """The fact a sentence must come from, when it forgot to cite and only one holds all its numbers."""
    used = numbers(text)
    matches = [k for k, f in facts.items() if f.agent != "compare" and used <= numbers(f.text)]
    return matches if used and len(matches) == 1 else []


ADVICE = re.compile(r"\b((you|investors) should|(i|we) (would )?(recommend|suggest|advise))\b.{0,60}\b(buy|sell|short|hold|invest|avoid)|"
                    r"\b(good|great|bad) (buy|investment)\b|\bconsider (buying|selling|shorting)\b", re.I)


def problem(text: str, cites: list[str], facts: dict[str, Fact], also_allowed: str = "") -> str | None:
    """Why a sentence can't be trusted, or None if it holds up."""
    unknown = [c for c in cites if c not in facts]
    if unknown or not cites:
        return f'"{text}" cites {", ".join(unknown) or "nothing"}, which is not a fact id.'
    if re.search(r"\b[FD]\d+\b|\bfacts?\b", text):
        return f'"{text}" mentions fact ids or "facts". Write for the reader and put ids only in cites.'
    if ADVICE.search(text):
        return f'"{text}" gives trading advice.'
    allowed = numbers(" ".join(facts[c].text for c in cites)) | numbers(also_allowed)
    made_up = [n for n in numbers(text) if not any(abs(n - a) < 1e-9 for a in allowed)]
    if made_up:
        return f'"{text}" uses {", ".join(f"{n:g}" for n in made_up)}, which is not in the facts it cites.'
    return None
