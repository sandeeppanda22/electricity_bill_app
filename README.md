# Electricity Bill Splitter

Splits one main electricity bill among the users who have sub-meters.

## How the bill is split
1. Rate = total bill ÷ units on the main meter (rounded, 1 decimal by default)
2. Each user pays: their units × rate
3. Leftover = total bill − all users' (units × rate), split equally
4. Water bill (optional) = water amount ÷ number of people, added to each user

Example, 10-2026: 5223 ÷ 860 = 6.1. Then 3050 + 842 + 824 = 4716, leftover 507 ÷ 3 = 169, water 183 ÷ 5 = 37.
Totals: Sandeep 3256, Sourav 1048, Somun 1030.

## Run on your Mac
1. Create the database and tables, either way:
   - Neon: open the SQL Editor and run `db/schema.sql` (uses the database Neon already gave you)
   - psql: `psql "<connection string to any database>" -f db/create_database.sql` (creates `electricity_bill`, then the tables; if you use this, end your `DATABASE_URL` with `/electricity_bill?sslmode=require`)
2. Copy `.env.example` to `.env` and paste your Neon connection string
3. `./build.sh install`
4. `./build.sh run`, then open http://localhost:8000
5. `./build.sh test` (the database tests run only when DATABASE_URL is set; they use year 1999 and clean up after themselves)

## Deploy on Render
1. Push this folder to a Git repository
2. In Render, choose New > Blueprint and pick the repository (it reads `render.yaml`)
3. When asked, set `DATABASE_URL` to your Neon connection string (keep `?sslmode=require`)
4. Open the Render URL once it has deployed
# electricity_bill_app
