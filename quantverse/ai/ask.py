"""Ask: a question in plain words, answered only from computed findings and stored documents.

A LangGraph flow: route -> gather -> retrieve -> write -> check -> (write once more | finish).
The model picks services and phrases the answer. Code computes every number and rejects any
sentence whose citations or numbers do not hold up.
"""
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from .. import universe
from ..replay import NotAvailable, Replay
from ..services.day import SERVICES, Missing, attempt
from ..services.report import Evidence, event_evidence
from . import ollama, retrieval

KEYWORDS = {
    "options": r"option|put|call|implied|skew|\biv\b|contract|flow",
    "moves": r"why|move|moved|drop|fell|fall|jump|rose|rally|crash|news|cause|happened|filing|earnings",
    "gaps": r"gap|open(?:ing)?\b|overnight|tomorrow|cpi|inflation|jobs|fed\b|fomc|macro",
    "risk": r"risk|volatil|drawdown|loss|safe|danger|var\b|beta",
}


class Sentence(BaseModel):
    text: str
    evidence: list[str]
    findings: list[str]


class Answer(BaseModel):
    question: str
    ticker: str
    day: date
    mode: Literal["ai", "summary"]
    note: str | None = None
    headlines: list[str]          # measured by code, always present
    sentences: list[Sentence]     # written by the model and checked, or the findings themselves
    evidence: list[Evidence]
    services: list[str]
    missing: dict[str, str]
    rejected: int


class Fact(TypedDict):
    text: str
    evidence: list[str]
    finding: str | None


class State(TypedDict, total=False):
    question: str
    ticker: str
    requested: date | None
    replay: Replay
    services: list[str]
    facts: dict[str, Fact]
    evidence: dict[str, Evidence]
    missing: dict[str, str]
    headlines: list[str]
    sentences: list[Sentence]
    problems: list[str]
    tries: int
    rejected: int
    note: str | None


def find_ticker(question: str) -> str | None:
    known = {a["ticker"]: a["name"] for a in universe.assets()}
    for word in re.findall(r"\b[A-Z]{2,5}\b", question):
        if word in known:
            return word
    lowered = question.lower()
    names = {re.split(r"[ &']", n)[0].lower(): t for t, n in known.items() if t in universe.STOCKS}
    names |= {"google": "GOOGL", "facebook": "META", "s&p": "SPY", "nasdaq": "QQQ", "russell": "IWM", "exxon": "XOM",
              "general electric": "GE", "bank of america": "BAC", "eli lilly": "LLY", "home depot": "HD"}
    for name in ("home", "bank", "eli"):
        names.pop(name, None)
    return next((t for n, t in names.items() if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", lowered)), None)


def route(state: State) -> State:
    """Choose services. Keywords alone are enough when the model is off."""
    question = state["question"]
    picked = [s for s, pattern in KEYWORDS.items() if re.search(pattern, question.lower())]
    note = None
    if not picked:
        try:
            reply = ollama.chat(
                "Choose which services help answer a question about a US stock or ETF. options: option trading activity. "
                "moves: why the price moved. gaps: how the next session may open. risk: how risky it is.",
                question, {"type": "object", "required": ["services"], "properties": {"services": {
                    "type": "array", "minItems": 1, "items": {"type": "string", "enum": list(SERVICES)}}}}, timeout=30)
            picked = [s for s in SERVICES if s in reply["services"]]
        except ollama.Unavailable as e:
            note = str(e)
    return {"services": picked or list(SERVICES), "note": note, "tries": 0, "rejected": 0,
            "replay": Replay.at(state["ticker"], state["requested"])}


def gather(state: State) -> State:
    names = state["services"]
    with ThreadPoolExecutor(4) as workers:
        reports = list(workers.map(lambda s: attempt(s, state["ticker"], state["requested"]), names))
    facts, evidence, missing, headlines = {}, {}, {}, []
    for name, r in zip(names, reports, strict=True):
        if isinstance(r, Missing):
            missing[name] = r.reason
            continue
        headlines.append(r.headline)
        evidence |= {e.id: e for e in r.evidence}
        for f in r.findings:
            facts[f"F{len(facts) + 1}"] = Fact(text=f.text, evidence=f.evidence, finding=f.id)
    return {"facts": facts, "evidence": evidence, "missing": missing, "headlines": headlines}


def retrieve(state: State) -> State:
    facts, evidence = dict(state["facts"]), dict(state["evidence"])
    day = state["replay"].day
    for n, hit in enumerate(retrieval.search(f"{state['question']} {day:%B %Y}", state["replay"], state["ticker"], 4), 1):
        evidence[hit["id"]] = event_evidence(hit)
        text = f"[published {hit['occurred_at']:%d %B %Y}] {hit['title']}. {hit['detail'][:900]}"
        facts[f"D{n}"] = Fact(text=text, evidence=[hit["id"]], finding=None)
    return {"facts": facts, "evidence": evidence}


WRITER = """You explain market data to a reader who is not an expert, using ONLY the facts given.

Rules:
- Answer the question in 2 to 5 short sentences of plain English. Start with the direct answer.
- State the actual numbers and names from the facts. "It fell 5.33%" is good, "it fell a lot" is not.
- Copy numbers exactly. Never calculate, round or add outside knowledge.
- Put the ids of the facts a sentence uses in `cites`, never in the sentence itself.
- F facts are measurements for the day asked about. D facts are documents: use one only if it answers the question,
  and give its date.
- "Linked to" means the timing fits. Do not claim it was the cause, and do not call news good or bad.
- If the facts do not hold the answer, say plainly that no cause or answer was found in the loaded data.
- Never advise buying or selling.

Example. Facts: F1: XYZ fell 4.20%, 3.1 times a normal day. F2: Most likely linked to: XYZ filed an 8-K: quarterly results.
Question: Why did XYZ drop?
Good answer: {"sentences": [{"text": "XYZ fell 4.20%, about 3.1 times a normal day.", "cites": ["F1"]},
{"text": "The timing fits its quarterly results, which it filed just before.", "cites": ["F2"]}]}"""
SCHEMA = {"type": "object", "required": ["sentences"], "properties": {"sentences": {
    "type": "array", "minItems": 1, "maxItems": 5, "items": {
        "type": "object", "required": ["text", "cites"], "properties": {
            "text": {"type": "string"}, "cites": {"type": "array", "minItems": 1, "items": {"type": "string"}}}}}}}


def write(state: State) -> State:
    facts = "\n".join(f"{k}: {f['text']}" for k, f in state["facts"].items())
    prompt = f"Ticker: {state['ticker']}\nDay: {state['replay'].day:%d %B %Y}\nFacts:\n{facts}\n\nQuestion: {state['question']}"
    if state.get("problems"):
        prompt += "\n\nYour last answer was rejected. Fix this:\n- " + "\n- ".join(state["problems"])
    tries = state["tries"] + 1
    try:
        reply = ollama.chat(WRITER, prompt, SCHEMA)
    except ollama.Unavailable as e:
        return {"tries": 9, "problems": [], "note": str(e), "sentences": state.get("sentences", [])}
    good, problems = [], []
    for s in reply.get("sentences", []):
        cites = [c.strip("[]() ") for c in s["cites"]]
        problem = check_sentence(s["text"], cites, state["facts"], state["question"])
        if problem:
            problems.append(problem)
            continue
        if any(s["text"].strip() == g.text for g in good):
            continue
        used = [state["facts"][c] for c in cites]
        good.append(Sentence(text=s["text"].strip(), evidence=sorted({e for f in used for e in f["evidence"]}),
                             findings=[f["finding"] for f in used if f["finding"]]))
    measured = any(g.findings for g in good)
    if good and measured and not any(numbers(g.text) for g in good):
        problems.append("The answer has no numbers. State the actual figures from the facts.")
    keep = good if len(good) >= len(state.get("sentences", [])) else state["sentences"]
    return {"tries": tries, "problems": problems, "sentences": keep,
            "rejected": state["rejected"] + len(reply.get("sentences", [])) - len(good)}


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def check_sentence(text: str, cites: list[str], facts: dict[str, Fact], question: str = "") -> str | None:
    """Why a sentence can't be trusted, or None if it holds up."""
    unknown = [c for c in cites if c not in facts]
    if unknown or not cites:
        return f'"{text}" cites {", ".join(unknown) or "nothing"}, which is not a fact id.'
    if re.search(r"\b[FD]\d+\b|\bfacts?\b", text):
        return f'"{text}" mentions fact ids or "facts". Write for the reader and put ids only in cites.'
    allowed = numbers(" ".join(facts[c]["text"] for c in cites)) | numbers(question)
    made_up = [n for n in numbers(text) if not any(abs(n - a) < 1e-9 for a in allowed)]
    if made_up:
        return f'"{text}" uses {", ".join(f"{n:g}" for n in made_up)}, which is not in the facts it cites.'
    if re.search(r"\b(you should|we recommend|i recommend|consider) (buy|sell|short)", text.lower()):
        return f'"{text}" gives trading advice.'
    return None


def after_write(state: State) -> str:
    return "write" if state["problems"] and state["tries"] < 2 else END


def build():
    graph = StateGraph(State)
    for node in (route, gather, retrieve, write):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "route")
    graph.add_edge("route", "gather")
    graph.add_edge("gather", "retrieve")
    graph.add_edge("retrieve", "write")
    graph.add_conditional_edges("write", after_write, ["write", END])
    return graph.compile()


FLOW = build()
ADVICE = re.compile(r"\b(should|shall|can|do) (i|we)\b.*\b(buy|sell|short|invest|hold)\b|\bgood (buy|investment)\b", re.I)
NO_ADVICE = "QuantVerse does not give buy or sell advice. Here is what the data showed."


def ask(question: str, ticker: str | None = None, requested: date | None = None) -> Answer:
    ticker = ticker or find_ticker(question)
    if not ticker:
        raise NotAvailable("Name a covered ticker or company in the question, such as SPY or Nvidia.")
    state = FLOW.invoke({"question": question, "ticker": ticker, "requested": requested})
    sentences, mode = state["sentences"], "ai"
    if not sentences:
        mode = "summary"
        sentences = [Sentence(text=f["text"], evidence=f["evidence"], findings=[f["finding"]])
                     for f in state["facts"].values() if f["finding"]][:6]
    note = state.get("note")
    if mode == "summary" and not note:
        note = "The AI's wording failed its fact check, so these are the measured findings."
    if ADVICE.search(question):
        note = NO_ADVICE if not note else f"{NO_ADVICE} {note}"
    used = {e for s in sentences for e in s.evidence}
    return Answer(question=question, ticker=ticker, day=state["replay"].day, mode=mode, note=note,
                  headlines=state["headlines"], sentences=sentences,
                  evidence=[e for k, e in state["evidence"].items() if k in used], services=state["services"],
                  missing=state["missing"], rejected=state["rejected"])
