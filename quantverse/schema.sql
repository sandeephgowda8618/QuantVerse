-- The only schema. Safe to run repeatedly.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS assets (
    ticker      text PRIMARY KEY,
    name        text NOT NULL,
    kind        text NOT NULL CHECK (kind IN ('index_etf', 'sector_etf', 'stock')),
    sector_etf  text,
    cik         text
);

CREATE TABLE IF NOT EXISTS prices (
    ticker     text NOT NULL REFERENCES assets,
    date       date NOT NULL,
    open       double precision NOT NULL,
    high       double precision NOT NULL,
    low        double precision NOT NULL,
    close      double precision NOT NULL,
    adj_close  double precision NOT NULL,
    volume     bigint NOT NULL,
    source     text NOT NULL,
    PRIMARY KEY (ticker, date)
);

-- One row per ticker and day, summarised from the raw option chains.
CREATE TABLE IF NOT EXISTS options_daily (
    ticker         text NOT NULL REFERENCES assets,
    date           date NOT NULL,
    call_volume    bigint NOT NULL,
    put_volume     bigint NOT NULL,
    call_oi        bigint NOT NULL,
    put_oi         bigint NOT NULL,
    call_premium   double precision,
    put_premium    double precision,
    opening_share  double precision,   -- share of volume in contracts trading above open interest
    zero_dte_share double precision,
    iv_30          double precision,
    skew_30        double precision,   -- 25-delta put IV minus 25-delta call IV
    term_slope     double precision,   -- 90-day IV minus 30-day IV
    PRIMARY KEY (ticker, date)
);

-- Things that happened, stamped with the moment they became public.
CREATE TABLE IF NOT EXISTS events (
    id           text PRIMARY KEY,
    kind         text NOT NULL,
    ticker       text REFERENCES assets,
    occurred_at  timestamptz NOT NULL,
    title        text NOT NULL,
    detail       text NOT NULL DEFAULT '',
    source       text NOT NULL,
    url          text,
    payload      jsonb NOT NULL DEFAULT '{}',
    embedding    vector(768),
    tsv          tsvector GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || detail)) STORED
);
CREATE INDEX IF NOT EXISTS events_time ON events (occurred_at DESC);
CREATE INDEX IF NOT EXISTS events_ticker_time ON events (ticker, occurred_at DESC);
CREATE INDEX IF NOT EXISTS events_tsv ON events USING gin (tsv);

-- Release dates published in advance. Holds no outcomes, so looking ahead here is not cheating.
CREATE TABLE IF NOT EXISTS calendar (
    kind        text NOT NULL CHECK (kind IN ('cpi', 'jobs', 'fomc')),
    release_at  timestamptz NOT NULL,
    PRIMARY KEY (kind, release_at)
);

CREATE TABLE IF NOT EXISTS load_runs (
    id        bigserial PRIMARY KEY,
    source    text NOT NULL,
    started   timestamptz NOT NULL DEFAULT now(),
    finished  timestamptz,
    rows      integer,
    status    text NOT NULL DEFAULT 'running',
    detail    text
);

CREATE TABLE IF NOT EXISTS evaluations (
    service  text PRIMARY KEY,
    run_at   timestamptz NOT NULL DEFAULT now(),
    result   jsonb NOT NULL
);
