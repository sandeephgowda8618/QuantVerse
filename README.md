# QuantVerse

Replayable market intelligence. Pick a ticker and any past trading day, and four services tell you what was going on,
using only what was public by that day's close.

| Service | Question it answers |
|---|---|
| Options Flow | Is today's options activity unusual, and which way does it lean? |
| Move Explainer | How much of the move was the market, the sector or the stock, and what came out around it? |
| Macro Gap | How might the next session open, given the releases due before the bell? |
| Risk | How risky is this ticker compared with its own past, and what is driving it? |

**Ask** answers questions in plain words. Code computes every number; a local model only phrases the answer, and any
sentence whose numbers or citations don't hold up is thrown away.

## Run it

Needs Docker, Python 3.12 and, for AI wording, [Ollama](https://ollama.com). No API keys.

```sh
docker compose up -d db
python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m quantverse load --sample    # index ETFs through the 2020 crash, in seconds
.venv/bin/python -m quantverse serve            # http://127.0.0.1:8000/docs
```

Try `/v1/day/SPY?day=2020-03-16`.

For everything (50 tickers, 2007 to today, options 2008 to 2025):

```sh
git clone --depth 1 https://github.com/anahatsingh-ui/options-dataset-hist data/raw/options   # 2.9 GB
ollama pull llama3.1 && ollama pull nomic-embed-text
.venv/bin/python -m quantverse load             # a few minutes; safe to stop and rerun
.venv/bin/python -m quantverse evaluate
```

## How it fits together

```
Yahoo, SEC EDGAR, FRED, Federal Reserve, GDELT      option chains (53.4M rows, Parquet)
                  \                                   /  DuckDB
                   Postgres + pgvector  <- daily summaries
                             |
                    Replay (one day, one cutoff)
                             |
          options · moves · gaps · risk  ->  Ask (LangGraph + Ollama)
                             |
                          FastAPI
```

- `quantverse/replay.py` is the only way services read market data, and it stops at the replay day's 4 pm close.
  A test deletes all later data and checks that no answer changes.
- `quantverse/ingest/` loads data, `services/` holds the four services, `ai/` search and Ask, `evaluate/` the checks below.

## How good is it?

Measured by `quantverse evaluate`, with thresholds set beforehand. Weak results are listed too.

| Check | Result |
|---|---|
| Risk: losses beyond the 5% limit, 50 tickers | 5.05% of days (1.12% for the 1% limit) |
| Gaps: odds of a large gap, against always quoting the usual rate, 2012–2025 | 11.5% less error; 9.0% on release days |
| Gaps: range meant to hold 80% of opens | held 80.9% |
| Gaps: direction | **no better than the usual rate** |
| Moves: 30 well-known days chosen by hand | 30 matched. These are easy, famous cases |
| Moves: earnings as top cause | 59% of big stock-specific days, 0.6% of calm days |
| Options: move after an unusual-volume day | **no clear difference** from other days |

## Limits

- Option chains cover SPY, QQQ and IWM. The dataset is a mirror; the original went offline in 2026.
- Prices are daily, so moves inside a day are not separated. Yahoo prices are for personal use.
- A matching time shows what could have caused a move, not what did.
- Headlines load per ticker and day (`POST /v1/news/{ticker}`), from GDELT since 2017 or Alpaca with a free key.
- Not investment advice.

## Credits

QuantVerse began as a four-person team project. Version 2 is a ground-up rebuild of its four services.
