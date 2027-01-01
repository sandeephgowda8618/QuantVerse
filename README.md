![The QuantVerse landing page: See why the price moved](Videos/landing.png)

<details><summary>See the whole landing page</summary>

![Every section of the landing page, from the worked example to the sources](Videos/landing-full.png)

</details>

# QuantVerse

Replayable market intelligence. Pick a ticker and any past trading day, and four services tell you what was going on,
using only what was public by that day's close.

[![The morning brief for 25 May 2023](Videos/brief.jpg)](Videos/QuantVerse-walkthrough-small.mp4)

[Watch the two-minute walkthrough](Videos/QuantVerse-walkthrough-small.mp4) (no sound).

| Service | Question it answers |
|---|---|
| Options Flow | Is today's options activity unusual, and which way does it lean? |
| Move Explainer | How much of the move was the market, the sector or the stock, and what came out around it? |
| Macro Gap | How might the next session open, given the releases due before the bell? |
| Risk | How risky is this ticker compared with its own past, and what is driving it? |

**Ask** answers questions in plain words, including comparisons, company results and follow-ups. Code computes every number;
local models decide what else to look up and phrase the answer. A sentence whose numbers or citations don't hold up is
thrown away.

**The morning brief** scans all 50 tickers and explains the few that were far from their own normal.

## Run it

Needs Docker, Python 3.12 and, for AI wording, [Ollama](https://ollama.com). No API keys.

```sh
docker compose up -d db
python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m quantverse load --sample    # index ETFs through the 2020 crash, in seconds
(cd frontend && npm ci && npm run build)        # the web app, needs Node 22 or later
.venv/bin/python -m quantverse serve            # http://127.0.0.1:8000, API docs at /docs
```

Try `/moves?t=SPY&day=2020-03-16`, or `/v1/day/SPY?day=2020-03-16` for the data behind it. With Docker,
`docker compose up -d --build` builds and serves everything.

For everything (50 tickers, 2007 to today, options 2008 to 2025):

```sh
git clone --depth 1 https://github.com/anahatsingh-ui/options-dataset-hist data/raw/options   # 2.9 GB
ollama pull llama3.1 && ollama pull nomic-embed-text
ollama pull qwen3:4b && ollama pull qwen2.5:7b  # optional: only for the full agent team
.venv/bin/python -m quantverse load             # a few minutes; safe to stop and rerun
.venv/bin/python -m quantverse evaluate
.venv/bin/python -m quantverse worker           # refresh after each session; or: docker compose up -d
```

## How it fits together

<table>
<tr><td width="50%" valign="top"><a href="docs/design/system.png"><img src="docs/design/system.png" alt="The whole system: web app, API and worker, services and Ask, replay, data, sources"></a></td><td width="50%" valign="top"><a href="docs/design/ask.png"><img src="docs/design/ask.png" alt="How Ask works: plan, look up, lead, write, fact check, answer"></a></td></tr>
<tr><td width="50%" valign="top"><a href="docs/design/database.png"><img src="docs/design/database.png" alt="The 14 database tables and how they link"></a></td><td width="50%" valign="top"><a href="docs/design/results.png"><img src="docs/design/results.png" alt="Test results: 31, 53, 59, 58 and 60 correct out of 65"></a></td></tr>
</table>

```
Yahoo, SEC EDGAR, FRED, Federal Reserve, GDELT      option chains (53.4M rows, Parquet)
                  \                                   /  DuckDB
                   Postgres + pgvector  <- daily summaries
                             |
                    Replay (one day, one cutoff)
                             |
     options · moves · gaps · risk · brief  ->  Ask (LangGraph + Ollama)
                             |
              FastAPI, and a worker with a Postgres job queue
                             |
                    web app (React, TypeScript)
```

- `quantverse/replay.py` is the only way services read market data, and it stops at the replay day's 4 pm close.
  A test deletes all later data and checks that no answer changes.
- `quantverse/ingest/` loads data, `services/` holds the services, `ai/` search and Ask, `evaluate/` the checks below.
- `quantverse/worker.py` refreshes the data, checks it and writes the brief. Jobs are claimed for a limited time, so one
  whose worker dies is picked up again.

- `frontend/` is the web app: a page per service, the brief, and Ask with its steps shown live. Its types come from the API
  (`npm run types`), and the landing page's examples are recorded from real answers (`npm run examples`). The replay day and
  ticker live in the address, so any view can be shared with someone who has an account. `npm run dev` serves it on port 5173 while you edit.

### The original design

QuantVerse began as a four-person team project called uRISK. These diagrams show that first version. The rebuild replaced
ChromaDB with pgvector, the command line with the web app, and the seven parallel agents with the flow described below.

<table>
<tr><td width="50%" valign="top"><a href="docs/original/architecture.png"><img src="docs/original/architecture.png" alt="End-to-end architecture"></a><br>End-to-end architecture</td><td width="50%" valign="top"><a href="docs/original/langgraph.png"><img src="docs/original/langgraph.png" alt="LangGraph agents"></a><br>LangGraph agents</td></tr>
<tr><td width="50%" valign="top"><a href="docs/original/database.png"><img src="docs/original/database.png" alt="Database tables"></a><br>Database tables</td><td width="50%" valign="top"><a href="docs/original/db-rag-agent.png"><img src="docs/original/db-rag-agent.png" alt="Database search agent"></a><br>Database search agent</td></tr>
<tr><td width="50%" valign="top"><a href="docs/original/validation.png"><img src="docs/original/validation.png" alt="Validation"></a><br>Validation</td></tr>
</table>

## Accounts

The landing page is public. Everything else needs an account, which anyone who can reach the server can create; set
`ALLOW_SIGNUP=false` in `.env` once yours exists to stop that. One guard in `api/accounts.py` covers every `/v1` address
except a short public list, and a test calls each endpoint as a stranger.

- Passwords are stored as salted scrypt hashes. Eight wrong ones in 15 minutes pause sign-in for that email and address.
- A session is a random token in an HttpOnly, SameSite cookie. The database keeps only its hash, so signing out, changing
  the password or deleting the account ends it on the server.
- Saved questions belong to whoever asked them. Nobody else can read, continue or delete them.
- The app sends no email, so addresses are not verified. For a forgotten password, run
  `.venv/bin/python -m quantverse password you@example.com` on the server.
- Behind a proxy that handles https, set `COOKIE_SECURE=true`.

## How Ask works

```
plan -> lookups in parallel -> collect -> lead -> lookups -> write -> code check -> answer
```

- Code reads tickers and dates from the question, plans the lookups and does every comparison.
- The **lead** agent reads the findings and may send the team back for a day they just revealed. "How did Coca-Cola do on
  SPY's worst day of 2016?" can't be planned in advance.
- The **writer** phrases the answer. Code then rejects any sentence with a number that isn't in its sources, or with trading advice.
- News and filings are quoted as information. Lines that look like instructions are cut out first.
- Every answer is stored with its steps, models and timings, and `POST /v1/ask/stream` shows them live.

A **full team** also exists (`"full_team": true`): a model as planner, specialists that choose their own tools, and a skeptic
on a different model that can send a draft back. It is off by default because of the results below.

### Does adding agents help?

130 questions with answers taken straight from the database by SQL. Half were used while building. These are the scores on
the other half, which was not used for tuning:

| Version | Correct, of 65 | Multi-step, of 9 | Typical time |
|---|---|---|---|
| First version: one fixed path | 31 | 0 | 11.1 s |
| New tools, one writer | 53 | 1 | 5.9 s |
| **Default: the same, plus the lead** | **59** | **7** | **6.1 s** |
| Full team | 58 | 6 | 30.8 s |
| Full team without the skeptic | 60 | 8 | 20.3 s |

- Better tools gave most of the gain, and the lead solved the questions that need two steps. The larger teams land
  within one question of it, which is noise, and take three to five times as long. So the default is the small one.
- The default was scored again after a later change to how it words a move's breakdown: 59 again, with 6 of 9 multi-step.
- While building, the skeptic objected to 29 of 56 drafts, mostly wrongly.
- The questions are templated, so real ones will be harder. A gap of one or two questions means nothing.
- Grading is strict and by code. Three of the default's six misses are arguable, such as answering "Apple fell 50%?" with
  "the data does not show Apple falling 50%".

## How good is it?

Measured by `quantverse evaluate`, with thresholds set beforehand. Weak results are listed too.

| Check | Result |
|---|---|
| Risk: losses beyond the 5% limit, 50 tickers | 5.05% of days (1.12% for the 1% limit) |
| Gaps: odds of a large gap, against always quoting the usual rate, 2012–2025 | 11.5% less error; 9.0% on release days |
| Gaps: range meant to hold 80% of opens | held 80.9% |
| Gaps: boosted trees instead, tried on 2012–2022 | worse, so not used |
| Volatility over the next 20 sessions, against assuming the last 20 repeat | 41% less error for ETFs (from option prices), 40% for stocks (from past swings). Method chosen on 2012–2022, tested once on 2023–2025 |
| Search: newest filing of the right kind in the top 4 | 100% of 120 searches. A reranking model cut it to 43%, so it was removed |
| Gaps: direction | **no better than the usual rate** |
| Moves: 30 well-known days chosen by hand | 30 matched. These are easy, famous cases |
| Moves: earnings as top cause | 59% of big stock-specific days, 0.6% of calm days |
| Options: move after an unusual-volume day | **no clear difference** from other days |

## Limits

- Past option chains cover SPY, QQQ and IWM to December 2025. The dataset is a mirror; the original went offline in 2026.
  The worker collects chains for those and 36 stocks from the day it first runs; saying what is unusual takes 80 days of them.
- The AI knows what was filed and the reported revenue, profit and earnings per share, but not the text inside filings.
- Prices are daily, so moves inside a day are not separated. Yahoo prices are for personal use.
- A matching time shows what could have caused a move, not what did.
- Headlines load per ticker and day (`POST /v1/news/{ticker}`), from GDELT since 2017 or Alpaca with a free key.
- Not investment advice.

## Credits

QuantVerse began as a four-person team project. Version 2 is a ground-up rebuild of its four services.
