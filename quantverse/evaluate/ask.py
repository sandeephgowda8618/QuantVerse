"""Scores each version of Ask on the same questions:  python -m quantverse.evaluate.ask tune team solo [--steps]

`tune` questions may be looked at while improving the app. `final` ones are only for the closing score.
"""
import json
import sys
from datetime import date

from ..ai import team
from ..config import settings
from . import benchmark

VERSIONS = {
    "default": team.Setup(),                           # rules plan, tools run in parallel, a lead follows up, one writer
    "solo": team.Setup(lead=False),
    "team": team.FULL,                                 # a model in every role
    "team_no_skeptic": team.Setup(planner=True, specialists=True),
}


def answer(version: str, question: str, day: date) -> dict:
    a = team.ask(question, None, day, setup=VERSIONS[version])
    return dict(short=a.short, answered=a.answered, sentences=[s.text for s in a.sentences], evidence=[e.id for e in a.evidence],
                note=a.note, mode=a.mode, tokens=sum(s.tokens for s in a.trace),
                trace=[f"{s.agent} {s.action}: {s.detail} ({s.seconds}s)" for s in a.trace])


def run(half: str, version: str, kinds: list[str] | None = None) -> dict:
    result = benchmark.run(lambda q, d: answer(version, q, d), half, kinds)
    folder = settings.data_dir / "benchmark"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{half}-{version}{'-' + '-'.join(kinds) if kinds else ''}.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    wanted = [a[2:] for a in sys.argv[2:] if a.startswith("--")] or None     # for example --steps
    for name in [a for a in sys.argv[2:] if not a.startswith("--")]:
        r = run(sys.argv[1], name, wanted)
        print(sys.argv[1], name, {k: v for k, v in r.items() if k != "rows"}, flush=True)
        if sys.argv[1] == "tune":
            for row in r["rows"]:
                if row["wrong"]:
                    print("  ", row["id"], row["question"], "|", row["wrong"], "|", (row["answer"] or {}).get("short"), flush=True)
