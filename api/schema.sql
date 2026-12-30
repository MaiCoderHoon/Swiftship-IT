-- SwiftShip schema. Safe to run more than once.
-- All money is whole cents (bigint). All timestamps are UTC.
-- Orphans are NOT blocked: tracking and invoice rows keep their order_id with no foreign key,
-- so Part B can raise them as exceptions.

CREATE TABLE IF NOT EXISTS load_batches (
    batch_id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source           text        NOT NULL CHECK (source IN ('erp', 'tracking', 'invoice')),
    file_name        text        NOT NULL,
    loaded_at        timestamptz NOT NULL DEFAULT now(),
    rows_read        integer     NOT NULL,
    rows_inserted    integer     NOT NULL,
    rows_duplicate   integer     NOT NULL,
    rows_quarantined integer     NOT NULL,
    -- Nothing disappears: every row read is inserted, a duplicate, or quarantined.
    CHECK (rows_read = rows_inserted + rows_duplicate + rows_quarantined)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id             text PRIMARY KEY,
    promised_at          timestamptz NOT NULL,
    order_value_cents    bigint      NOT NULL CHECK (order_value_cents >= 0),
    contracted_rate_cents bigint              CHECK (contracted_rate_cents >= 0),
    tier                 text        NOT NULL CHECK (tier IN ('Enterprise', 'Standard')),
    carrier              text,                 -- NULL = missing carrier code, shown as "Unassigned"
    status               text        NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Cancelled')),
    raw_promised_at      text        NOT NULL, -- original text, kept for debugging
    batch_id             bigint      REFERENCES load_batches (batch_id)
);

CREATE TABLE IF NOT EXISTS tracking_events (
    event_id      text PRIMARY KEY,
    order_id      text        NOT NULL,        -- no foreign key on purpose (orphans)
    status        text        NOT NULL
                  CHECK (status IN ('PickedUp', 'InTransit', 'Delayed', 'OutForDelivery', 'Delivered')),
    event_ts      timestamptz NOT NULL,
    raw_event_ts  text        NOT NULL,
    seq           bigint GENERATED ALWAYS AS IDENTITY, -- arrival order, events can arrive out of order
    batch_id      bigint      REFERENCES load_batches (batch_id)
);
CREATE INDEX IF NOT EXISTS tracking_events_order_idx ON tracking_events (order_id, event_ts);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id          text PRIMARY KEY,
    order_id            text        NOT NULL,  -- no foreign key on purpose (orphans)
    carrier             text,
    kind                text        NOT NULL CHECK (kind IN ('charge', 'refund_claim')),
    amount_cents        bigint      NOT NULL CHECK (amount_cents >= 0), -- converted to USD cents
    currency            text        NOT NULL,                           -- original currency
    original_amount_raw text        NOT NULL,                           -- original text, e.g. "EUR 12,50"
    invoiced_at         timestamptz NOT NULL,
    batch_id            bigint      REFERENCES load_batches (batch_id)
);
CREATE INDEX IF NOT EXISTS invoices_order_idx ON invoices (order_id);

CREATE TABLE IF NOT EXISTS quarantine (
    quarantine_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source         text        NOT NULL CHECK (source IN ('erp', 'tracking', 'invoice')),
    raw_record     jsonb       NOT NULL,
    reason         text        NOT NULL,       -- exact reason, e.g. "promised_at: cannot parse '31/31/2026'"
    record_hash    text        NOT NULL,       -- sha256 of the raw record
    quarantined_at timestamptz NOT NULL DEFAULT now(),
    batch_id       bigint      REFERENCES load_batches (batch_id),
    -- Re-loading the same bad record does not add a second row.
    UNIQUE (source, record_hash)
);

-- Part B. Rebuilt in full on every reconcile run (delete + insert in one transaction).
-- exposure_cents = money tied to the problem. counted_cents = the part added to totals.
-- Order-value problems (status conflict, SLA breach, stalled) count the order value once, on
-- the highest-priority one. Each invoice is counted once. So no loss is added twice.
CREATE TABLE IF NOT EXISTS exceptions (
    exception_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    exception_type text   NOT NULL CHECK (exception_type IN
                   ('sla_breach', 'billing_overcharge', 'stalled_shipment', 'orphan_conflict')),
    reason         text   NOT NULL,
    order_id       text   NOT NULL,
    invoice_id     text,                    -- set for billing problems
    carrier        text   NOT NULL,         -- 'Unassigned' when unknown
    tier           text,                    -- NULL for orphans (no ERP order)
    exposure_cents bigint NOT NULL CHECK (exposure_cents >= 0),
    counted_cents  bigint NOT NULL CHECK (counted_cents >= 0 AND counted_cents <= exposure_cents),
    detail         text   NOT NULL,
    as_of          timestamptz NOT NULL
);
