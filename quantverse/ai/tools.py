"""What the agents can look up. Every tool stops at the replay day, whatever date a model asks for."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from .. import db, universe
from ..replay import NotAvailable, Replay
from ..services import gaps, moves, options, risk
from ..services.report import Evidence, event_evidence
from . import retrieval, sentiment
from .facts import Fact, quote, say

NAMES = {a["ticker"]: a["name"] for a in universe.assets()}
RESULT_LABEL = {"revenue": "revenue", "net_income": "net profit", "eps": "earnings per share"}
OPTION_MEASURES = {"iv_30": "30-day implied volatility", "put_call": "puts traded per call", "activity": "options volume against normal",
                   "skew_30": "extra volatility on downside puts"}


@dataclass(frozen=True)
class Tool:
    run: Callable[..., list[Fact]]
    about: str
    inputs: dict[str, dict]

    def spec(self, name: str) -> dict:
        needed = [k for k, v in self.inputs.items() if not v.get("optional")]
        shape = {k: {x: y for x, y in v.items() if x != "optional"} for k, v in self.inputs.items()}
        return {"type": "function", "function": {"name": name, "description": self.about, "parameters": {
            "type": "object", "required": needed, "properties": shape}}}


TICKER = {"type": "string", "enum": list(NAMES), "description": "Ticker symbol"}
DAY = {"type": "string", "description": "Date as YYYY-MM-DD"}


def money(value: float) -> str:
    sign, size = "-" if value < 0 else "", abs(value)
    return f"{sign}${size / 1e9:,.2f} billion" if size >= 1e9 else f"{sign}${size / 1e6:,.0f} million"


class Toolbox:
    """All lookups for one question, fixed to one replay day."""

    def __init__(self, today: date):
        self.today = today

    def _replay(self, ticker: str, day: date | str | None) -> Replay:
        day = date.fromisoformat(day) if isinstance(day, str) else day or self.today
        if day > self.today:
            raise NotAvailable(f"{say(day)} is after {say(self.today)}, the day being replayed.", self.today)
        if ticker not in NAMES:
            raise NotAvailable(f"{ticker} is not covered.")
        return Replay.at(ticker, day)

    def _prices(self, replay: Replay, ticker: str) -> Evidence:
        return Evidence(id=f"prices-{ticker}-{replay.day}", kind="prices", source="Yahoo Finance", at=replay.cutoff,
                        title=f"{ticker} daily prices to {replay.day}", url=f"https://finance.yahoo.com/quote/{ticker}/history")

    def _span(self, ticker: str, start: str, end: str | None):
        replay = self._replay(ticker, end)
        prices = replay.prices(ticker)
        first = date.fromisoformat(start)
        window = prices[prices.index >= first]
        if len(window) < 2:
            raise NotAvailable(f"No {ticker} prices between {start} and {replay.day}.")
        return replay, prices, window

    @staticmethod
    def _findings(report, skip: tuple[str, ...] = ()) -> list[Fact]:
        listed = {e.id: e for e in report.evidence}
        when = f"{report.ticker}, {say(report.day)}: "
        return [Fact(text=when + f.text, evidence=[listed[e] for e in f.evidence], finding=f.id)
                for f in report.findings if f.id not in skip]

    # Moves
    def explain_move(self, ticker: str, day: str | None = None) -> list[Fact]:
        report = moves.report(ticker, self._replay(ticker, day).day)
        facts = self._findings(report)
        facts[0] = facts[0].model_copy(update=dict(
            measure="daily return", ticker=ticker, day=report.day, value=report.parts.total, shown=f"{report.parts.total:+.2f}%"))
        listed = {e.id: e for e in report.evidence}
        for c in report.causes[1:3]:
            facts.append(Fact(text=f"{ticker}, {say(report.day)}: also published in time to matter: {quote(c.title)}.",
                              evidence=[listed[c.evidence_id]]))
        return facts

    def price_change(self, ticker: str, start: str, end: str | None = None) -> list[Fact]:
        replay, _, window = self._span(ticker, start, end)
        change = (window.adj_close.iloc[-1] / window.adj_close.iloc[0] - 1) * 100
        fall = (window.adj_close / window.adj_close.cummax() - 1) * 100
        first, last = window.index[0], window.index[-1]
        source = [self._prices(replay, ticker)]
        return [Fact(text=f"{ticker} {'gained' if change >= 0 else 'lost'} {abs(change):.2f}% from {say(first)} to {say(last)}, "
                          "dividends included.", evidence=source, measure=f"return since {say(first)}", ticker=ticker, day=last,
                     value=round(change, 2), shown=f"{change:+.2f}%"),
                Fact(text=f"{ticker}'s deepest fall from a high in that period was {abs(fall.min()):.2f}%, reached on "
                          f"{say(fall.idxmin())}.", evidence=source)]

    def biggest_moves(self, ticker: str, start: str, end: str | None = None) -> list[Fact]:
        replay, prices, window = self._span(ticker, start, end)
        change = (prices.adj_close.pct_change() * 100).reindex(window.index).dropna()
        top = change.reindex(change.abs().sort_values(ascending=False).index).head(5)
        listing = "; ".join(f"{say(d)} {v:+.2f}%" for d, v in top.items())
        fall, rise = change.idxmin(), change.idxmax()
        source, span = self._prices(replay, ticker), f"from {say(window.index[0])} to {say(replay.day)}"
        ends = [Fact(text=f"{ticker}'s biggest one-day {word} {span} was on {say(d)}: {change[d]:+.2f}%.", evidence=[source])
                for word, d, real in (("fall", fall, change[fall] < 0), ("rise", rise, change[rise] > 0)) if real]
        return [*ends, Fact(text=f"{ticker}'s biggest daily moves from {say(window.index[0])} to {say(replay.day)}: {listing}.",
                     evidence=[source])]

    # Options
    def options_day(self, ticker: str, day: str | None = None) -> list[Fact]:
        report = options.report(ticker, self._replay(ticker, day).day)
        values = {m.name: m for m in report.metrics}
        facts = []
        for f in self._findings(report):
            name = f.finding.split(".")[1]
            if name in OPTION_MEASURES and values[name].value is not None:
                v, unit = values[name].value, values[name].unit
                shown = f"{v:.1f}%" if unit == "%" else f"{v:.2f}" if unit == "ratio" else f"{v:.1f}{'x' if unit == 'x' else ' points'}"
                f = f.model_copy(update=dict(measure=OPTION_MEASURES[name], ticker=ticker, day=report.day, value=v, shown=shown))
            facts.append(f)
        return facts

    def options_range(self, ticker: str, measure: str, start: str, end: str | None = None) -> list[Fact]:
        replay = self._replay(ticker, end)
        daily = replay.options_daily(ticker)
        if daily.empty:
            raise NotAvailable(f"There is no options history for {ticker}.")
        series = options.features(daily)[measure].dropna()
        series = series[series.index >= date.fromisoformat(start)]
        if series.empty:
            raise NotAvailable(f"There is no {OPTION_MEASURES[measure]} for {ticker} in that period.")
        scale, unit, places = (100, "%", 1) if measure == "iv_30" else (100, " points", 1) if measure == "skew_30" else (1, "", 2)

        def show(v: float) -> str:
            return f"{v * scale:.{places}f}{unit}"
        source = Evidence(id=f"chain-{ticker}-{replay.day}", kind="option_chain", source="option chains", at=replay.cutoff,
                          title=f"{ticker} option chains to {replay.day}")
        return [Fact(text=f"{ticker}'s {OPTION_MEASURES[measure]} from {say(series.index[0])} to {say(series.index[-1])} averaged "
                          f"{show(series.mean())}. The high was {show(series.max())} on {say(series.idxmax())} and the low "
                          f"{show(series.min())} on {say(series.idxmin())}.", evidence=[source])]

    # Macro
    def opening_gap(self, ticker: str, day: str | None = None) -> list[Fact]:
        report = gaps.report(ticker, self._replay(ticker, day).day)
        facts = self._findings(report)
        for i, f in enumerate(facts):
            if f.finding == "gaps.large":
                facts[i] = f.model_copy(update=dict(measure="chance of a large opening gap", ticker=ticker, day=report.day,
                                                    value=report.chance_large, shown=f"{report.chance_large:.0f}%"))
        return facts

    def latest_release(self, kind: str, day: str | None = None) -> list[Fact]:
        replay = self._replay("SPY", day)
        rows = db.query("SELECT * FROM events WHERE kind = %s AND occurred_at <= %s ORDER BY occurred_at DESC LIMIT 2",
                        (kind, replay.cutoff))
        if not rows:
            raise NotAvailable(f"No {risk.RELEASES[kind]} is stored before {replay.day}.")
        out = []
        for n, r in enumerate(rows):
            which = "The latest" if n == 0 else "The one before"
            body = quote(r["detail"])[:1100 if n == 0 else 300]
            decision = (r["payload"].get("decision") or "") if kind == "fomc" else ""
            lead = f"Decision: {decision}. " if decision else ""
            out.append(Fact(text=f"{which} {risk.RELEASES[kind]}, published {say(r['occurred_at'].date())}: {r['title']}. {lead}{body}",
                            evidence=[event_evidence(r)]))
        return out

    # Risk
    def risk_day(self, ticker: str, day: str | None = None) -> list[Fact]:
        report = risk.report(ticker, self._replay(ticker, day).day)
        facts = self._findings(report)
        measures = {"risk.score": ("risk score", report.score, f"{report.score:.0f} out of 100"),
                    "risk.loss_limit": ("expected daily loss limit", report.loss_limit_95, f"{report.loss_limit_95:.1f}%"),
                    "risk.beta": ("sensitivity to the market", report.beta, f"{report.beta}")}
        return [f.model_copy(update=dict(zip(("measure", "value", "shown"), measures[f.finding], strict=True),
                                         ticker=ticker, day=report.day)) if f.finding in measures else f for f in facts]

    # Research
    def company_results(self, ticker: str, quarter_end: str | None = None, day: str | None = None) -> list[Fact]:
        replay = self._replay(ticker, day)
        if ticker not in universe.STOCKS:
            raise NotAvailable(f"{ticker} is a fund, so it reports no results.")
        rows = db.query("SELECT * FROM results WHERE ticker = %s AND period = 'quarter' AND filed_at <= %s ORDER BY period_end DESC",
                        (ticker, replay.cutoff))
        if quarter_end:
            wanted = date.fromisoformat(quarter_end)
            close = [r for r in rows if abs((r["period_end"] - wanted).days) <= 20]
        else:
            close = [r for r in rows if r["period_end"] == rows[0]["period_end"]]
        if not close:
            raise NotAvailable(f"{NAMES[ticker]} had not reported that quarter's results by {say(replay.day)}, or they are not loaded.")
        found = {(r["metric"], r["period_end"]): r for r in rows}
        facts = []
        for r in close:
            shown = f"${r['value']:.2f}" if r["metric"] == "eps" else money(r["value"])
            before = next((v for (m, end), v in found.items() if m == r["metric"]
                           and 350 <= (r["period_end"] - end).days <= 380), None)
            change = ""
            if before and before["value"] > 0:
                growth = (r["value"] / before["value"] - 1) * 100
                change = f", {'up' if growth >= 0 else 'down'} {abs(growth):.1f}% from a year earlier"
            source = Evidence(id=r["filing_id"], kind="filing", source="SEC EDGAR", at=r["filed_at"],
                              title=f"{NAMES[ticker]} report filed {say(r['filed_at'].date())}",
                              url=f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={universe.CIKS[ticker][0]:010d}")
            facts.append(Fact(text=f"{NAMES[ticker]} ({ticker}) reported {RESULT_LABEL[r['metric']]} of {shown} for the quarter ended "
                                   f"{say(r['period_end'])}{change}.", evidence=[source], measure=f"quarterly {RESULT_LABEL[r['metric']]}",
                              ticker=ticker, day=replay.day, value=r["value"], shown=shown))
        return facts

    def search_documents(self, query: str, ticker: str = "SPY", day: str | None = None) -> list[Fact]:
        hits = retrieval.search(query, self._replay(ticker, day), ticker, 4)
        return [Fact(text=f"[published {say(h['occurred_at'].date())}] {quote(h['title'])}. {quote(h['detail'][:900])}".strip(),
                     evidence=[event_evidence(h)]) for h in hits]

    def headline_mood(self, ticker: str, day: str | None = None) -> list[Fact]:
        replay = self._replay(ticker, day)
        rows = db.query("SELECT * FROM events WHERE kind = 'news' AND ticker = %s AND occurred_at <= %s "
                        "AND occurred_at > %s::timestamptz - interval '3 days' ORDER BY occurred_at DESC LIMIT 40",
                        (ticker, replay.cutoff, replay.cutoff))
        if not rows:
            raise NotAvailable(f"No {ticker} headlines are loaded for the days before {say(replay.day)}.")
        scores = sentiment.score([r["title"] for r in rows])
        count = {k: sum(s["label"] == k for s in scores) for k in sentiment.LABELS}
        worst = min(range(len(rows)), key=lambda i: scores[i]["mood"])
        best = max(range(len(rows)), key=lambda i: scores[i]["mood"])
        facts = [Fact(text=f"Of {len(rows)} {ticker} headlines in the 3 days to {say(replay.day)}, a language model rated "
                           f"{count['positive']} positive, {count['negative']} negative and {count['neutral']} neutral in tone.",
                      evidence=[event_evidence(rows[i]) for i in dict.fromkeys((worst, best))])]
        for label, i in (("negative", worst), ("positive", best)):
            if scores[i]["label"] == label:
                facts.append(Fact(text=f"The most {label} headline: {quote(rows[i]['title'])}.", evidence=[event_evidence(rows[i])]))
        return facts

    def sets(self) -> dict[str, dict[str, Tool]]:
        start, end = {**DAY, "description": "First day, YYYY-MM-DD"}, {**DAY, "description": "Last day, YYYY-MM-DD", "optional": True}
        day, t = {**DAY, "optional": True}, TICKER
        fund = {"type": "string", "enum": list(universe.OPTION_TICKERS)}
        return {
            "moves": {
                "explain_move": Tool(self.explain_move, "Size of one day's move, what drove it and what was published around it.",
                                     {"ticker": t, "day": day}),
                "price_change": Tool(self.price_change, "Total return between two dates, and the deepest fall.",
                                     {"ticker": t, "start": start, "end": end}),
                "biggest_moves": Tool(self.biggest_moves, "The five biggest daily moves in a period.",
                                      {"ticker": t, "start": start, "end": end})},
            "options": {
                "options_day": Tool(self.options_day, "Options activity, implied volatility and standout contract on one day.",
                                    {"ticker": fund, "day": day}),
                "options_range": Tool(self.options_range, "High, low and average of one options measure over a period.",
                                      {"ticker": fund, "measure": {"type": "string", "enum": list(OPTION_MEASURES)},
                                       "start": start, "end": end})},
            "macro": {
                "opening_gap": Tool(self.opening_gap, "Odds and likely size of the next session's opening gap.",
                                    {"ticker": t, "day": day}),
                "latest_release": Tool(self.latest_release, "The latest inflation report, jobs report or Federal Reserve decision.",
                                       {"kind": {"type": "string", "enum": ["cpi", "jobs", "fomc"]}, "day": day})},
            "risk": {
                "risk_day": Tool(self.risk_day, "Risk score, loss limits and what drives them on one day.", {"ticker": t, "day": day}),
                "price_change": Tool(self.price_change, "Total return between two dates, and the deepest fall.",
                                     {"ticker": t, "start": start, "end": end})},
            "research": {
                "company_results": Tool(self.company_results, "A company's quarterly revenue, net profit and earnings per share.",
                                        {"ticker": {"type": "string", "enum": list(universe.STOCKS)},
                                         "quarter_end": {**DAY, "description": "Quarter end, YYYY-MM-DD. Leave out for the latest.",
                                                         "optional": True}}),
                "headline_mood": Tool(self.headline_mood, "Whether recent headlines about a ticker were positive or negative.",
                                      {"ticker": t, "day": day}),
                "search_documents": Tool(self.search_documents, "Search filings, Fed statements, economic releases and headlines.",
                                         {"query": {"type": "string"}, "ticker": t, "day": day})},
        }
