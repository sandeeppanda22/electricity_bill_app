# Electricity Bill Splitter

Splits one main electricity bill among the users who have sub-meters.

## How the bill is split
1. Rate = total bill ÷ units on the main meter (rounded, 1 decimal by default)
2. Each user pays: their units × rate
3. Leftover = total bill − all users' (units × rate), split equally
4. Water bill (optional) = water amount ÷ number of people, added to each user

Example, 10-2026: 5223 ÷ 860 = 6.1. Then 3050 + 842 + 824 = 4716, leftover 507 ÷ 3 = 169, water 183 ÷ 5 = 37.
Totals: Sandeep 3256, Sourav 1048, Somun 1030.

## Database
- The Neon connection strings are committed in `.env`. Nothing to set up on Render or locally.
- The first time the app starts, it builds the tables from `db/schema.sql` and records that in a small `schema_info` table.
  Every later start (restarts, redeploys) sees that record and skips the step, so saved data is never touched.
  `schema.sql` only uses `CREATE ... IF NOT EXISTS`.
- To change the tables later, add an additive step to `schema.sql` (e.g. `ADD COLUMN IF NOT EXISTS`) and raise `SCHEMA_VERSION` in `app/db.py` by 1.
- Table creation uses `DATABASE_URL_UNPOOLED` (direct connection); everything else uses `DATABASE_URL` (pooled).

## Run on your Mac
1. `./build.sh install`
2. `./build.sh run`, then open http://localhost:8000
3. `./build.sh test` runs the tests that need no database.
   `RUN_DB_TESTS=1 ./build.sh test` also runs the database tests. They write to the live Neon database,
   using year 1999 only, and delete those rows before and after.

## Deploy on Render
1. Push this folder to a private Git repository
2. In Render, choose New > Blueprint and pick the repository (it reads `render.yaml`)
3. Open the Render URL once it has deployed. The Render log shows "Database tables created." on the first start, and "Database already set up, nothing to do." after that
