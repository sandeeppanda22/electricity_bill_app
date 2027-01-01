-- Electricity Bill Splitter — database schema (PostgreSQL / Neon)
-- Run this once in the Neon SQL Editor before starting the app.

CREATE TABLE IF NOT EXISTS bill (
    id             SERIAL PRIMARY KEY,
    bill_month     DATE          NOT NULL UNIQUE,   -- always the 1st of the month
    total_amount   NUMERIC(12,2) NOT NULL,          -- amount on the main bill
    main_units     NUMERIC(12,2) NOT NULL,          -- units advanced on the main meter
    rate           NUMERIC(10,4) NOT NULL,          -- amount per unit used
    leftover       NUMERIC(12,2) NOT NULL,          -- total_amount - sum of user energy amounts
    water_amount   NUMERIC(12,2) NOT NULL DEFAULT 0,
    water_split    INTEGER       NOT NULL DEFAULT 1,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS bill_user (
    id             SERIAL PRIMARY KEY,
    bill_id        INTEGER       NOT NULL REFERENCES bill(id) ON DELETE CASCADE,
    position       INTEGER       NOT NULL,
    name           TEXT          NOT NULL,
    prev_reading   NUMERIC(12,2) NOT NULL,
    curr_reading   NUMERIC(12,2) NOT NULL,
    units          NUMERIC(12,2) NOT NULL,
    energy_amount  NUMERIC(12,2) NOT NULL,   -- units x rate
    shared_amount  NUMERIC(12,2) NOT NULL,   -- equal share of leftover
    water_amount   NUMERIC(12,2) NOT NULL,   -- equal share of water bill
    total_amount   NUMERIC(12,2) NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_bill_user_bill ON bill_user(bill_id);
