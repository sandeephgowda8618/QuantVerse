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

-- Company results as first reported. A row is usable from filed_at, never before.
CREATE TABLE IF NOT EXISTS results (
    ticker      text NOT NULL REFERENCES assets,
    metric      text NOT NULL CHECK (metric IN ('revenue', 'net_income', 'eps')),
    period      text NOT NULL CHECK (period IN ('quarter', 'year')),
    period_end  date NOT NULL,
    value       double precision NOT NULL,
    filed_at    timestamptz NOT NULL,
    filing_id   text NOT NULL,
    PRIMARY KEY (ticker, metric, period, period_end)
);

-- Every answer with its full trace. Rows sharing a conversation give follow-up questions their context.
CREATE TABLE IF NOT EXISTS answers (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation  uuid NOT NULL,
    question      text NOT NULL,
    context       text NOT NULL,
    answer        jsonb NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS answers_conversation ON answers (conversation, created_at);

-- The background worker's queue: one row per day and kind of job.
CREATE TABLE IF NOT EXISTS jobs (
    id           bigserial PRIMARY KEY,
    day          date NOT NULL,
    step         integer NOT NULL,
    kind         text NOT NULL,
    status       text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'done', 'skipped', 'failed')),
    tries        integer NOT NULL DEFAULT 0,
    worker       text,
    run_after    timestamptz NOT NULL DEFAULT now(),
    lease_until  timestamptz,
    started      timestamptz,
    finished     timestamptz,
    result       jsonb,
    detail       text,
    UNIQUE (day, kind)
);

CREATE TABLE IF NOT EXISTS briefs (
    day     date PRIMARY KEY,
    result  jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email       text NOT NULL UNIQUE CHECK (email = lower(email)),
    name        text NOT NULL,
    password    text NOT NULL,                 -- scrypt, never the password itself
    settings    jsonb NOT NULL DEFAULT '{}',
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Only a hash of each session's token is kept, so a copy of this table signs nobody in.
CREATE TABLE IF NOT EXISTS sessions (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    token       bytea NOT NULL UNIQUE,
    user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    agent       text NOT NULL DEFAULT '',
    created_at  timestamptz NOT NULL DEFAULT now(),
    seen_at     timestamptz NOT NULL DEFAULT now(),
    expires_at  timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_user ON sessions (user_id);

CREATE TABLE IF NOT EXISTS sign_in_failures (
    key  text NOT NULL,
    at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sign_in_failures_key ON sign_in_failures (key, at);

-- Answers from before there were accounts have no owner, and nobody can open them through the API.
ALTER TABLE answers ADD COLUMN IF NOT EXISTS user_id uuid REFERENCES users ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS answers_user ON answers (user_id, created_at DESC);
