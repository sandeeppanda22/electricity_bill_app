-- Electricity Bill Splitter: create the database, then its tables.
--
-- Run with psql (it needs psql because of the \gexec, \connect and \ir commands):
--     psql "postgresql://USER:PASSWORD@HOST/postgres?sslmode=require" -f db/create_database.sql
-- Connect to any existing database ("postgres" on a local install, "neondb" on Neon).
-- Safe to run again: nothing is dropped, and an existing database is left as it is.
--
-- If you would rather use the existing Neon database (neondb), skip this file
-- and just run db/schema.sql in the Neon SQL Editor.

-- 1. Create the database only if it does not exist yet (CREATE DATABASE has no IF NOT EXISTS).
SELECT 'CREATE DATABASE electricity_bill'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'electricity_bill')
\gexec

-- 2. Switch into it.
\connect electricity_bill

-- 3. Create the tables (schema.sql sits in the same folder as this file).
\ir schema.sql
