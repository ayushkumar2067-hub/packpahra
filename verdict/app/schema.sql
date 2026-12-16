CREATE TABLE IF NOT EXISTS verdicts (
 verdict_id UUID PRIMARY KEY, ecosystem TEXT NOT NULL, name TEXT NOT NULL,
 version TEXT NOT NULL, tarball_sha256 TEXT NOT NULL,
 action TEXT NOT NULL CHECK(action IN ('allow','quarantine','block')),
 risk_score REAL NOT NULL, body JSONB NOT NULL, created_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS pkg ON verdicts(ecosystem,name,version);
CREATE TABLE IF NOT EXISTS audit_entries (
 index BIGSERIAL PRIMARY KEY, verdict_id UUID UNIQUE NOT NULL REFERENCES verdicts,
 prev_hash TEXT NOT NULL, entry_hash TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now()
);
CREATE OR REPLACE FUNCTION immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'append only'; END; $$;
CREATE OR REPLACE TRIGGER immutable BEFORE DELETE OR UPDATE OR TRUNCATE ON audit_entries
FOR EACH STATEMENT EXECUTE FUNCTION immutable();
CREATE OR REPLACE TRIGGER immutable BEFORE DELETE OR UPDATE OR TRUNCATE ON verdicts
FOR EACH STATEMENT EXECUTE FUNCTION immutable();
CREATE TABLE IF NOT EXISTS sandbox_jobs (
 id UUID PRIMARY KEY REFERENCES verdicts, cache_key TEXT NOT NULL,
 features JSONB NOT NULL, sent_at TIMESTAMPTZ, final_id UUID REFERENCES verdicts
);
CREATE UNIQUE INDEX IF NOT EXISTS one_pending ON sandbox_jobs(cache_key) WHERE final_id IS NULL;
CREATE TABLE IF NOT EXISTS missing_suggestions (
 ecosystem TEXT NOT NULL, name TEXT NOT NULL, first_missing TIMESTAMPTZ NOT NULL DEFAULT now(),
 checked_at TIMESTAMPTZ NOT NULL DEFAULT now(), appeared_at TIMESTAMPTZ,
 PRIMARY KEY(ecosystem,name)
);
ALTER TABLE verdicts ALTER COLUMN risk_score DROP NOT NULL;
