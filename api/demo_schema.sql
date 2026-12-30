-- Changes made with the public site's demo buttons. These three tables are the ONLY ones the
-- web app can write. The real tables in schema.sql stay read-only for it.
-- Safe to run more than once. Money is whole cents (bigint).

-- Raw rows of each "dirty feed" press, exactly as generated (renamed columns included).
CREATE TABLE IF NOT EXISTS demo_feed_rows (
    row_id     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_no   integer     NOT NULL CHECK (batch_no > 0),
    made_at    timestamptz NOT NULL DEFAULT clock_timestamp(),
    source     text        NOT NULL CHECK (source IN ('erp', 'tracking', 'invoice')),
    file_name  text        NOT NULL,
    raw_record jsonb       NOT NULL
);

-- Each "fix and replay": which quarantined row, and what it was changed to.
CREATE TABLE IF NOT EXISTS demo_quarantine_fixes (
    fix_id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    made_at      timestamptz NOT NULL DEFAULT clock_timestamp(),
    source       text        NOT NULL CHECK (source IN ('erp', 'tracking', 'invoice')),
    record_hash  text        NOT NULL,   -- which quarantined row was edited
    fixed_record jsonb       NOT NULL
);

-- The audit log: one row per Approve / Resolve / Escalate press.
CREATE TABLE IF NOT EXISTS demo_actions (
    action_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    acted_at       timestamptz NOT NULL DEFAULT clock_timestamp(),
    exception_id   bigint NOT NULL,
    order_id       text   NOT NULL,
    reason         text   NOT NULL,
    invoice_id     text,
    action         text   NOT NULL CHECK (action IN ('approve', 'resolve', 'escalate')),
    amount_cents   bigint NOT NULL,      -- money at risk when the button was pressed
    exposure_cents bigint NOT NULL,      -- value exposed at the same moment
    view           text   NOT NULL CHECK (view IN ('live', 'demo'))
);
