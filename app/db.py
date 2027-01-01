"""Database access (Neon PostgreSQL via psycopg 3)."""
import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from app.calc import BillResult


ROOT = Path(__file__).resolve().parent.parent
SCHEMA_FILE = ROOT / "db" / "schema.sql"
SCHEMA_LOCK_ID = 7_410_001  # any fixed number; stops two starting instances building at once
SCHEMA_VERSION = 1  # raise by 1 only when schema.sql gets a new additive change (e.g. ADD COLUMN IF NOT EXISTS)


def _setting(name: str) -> str | None:
    """A value from the environment, else from the project's committed .env file."""
    if os.environ.get(name):
        return os.environ[name]
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.strip().startswith(f"{name}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def _url() -> str:
    url = _setting("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set in the environment or in .env.")
    return url


def ensure_schema() -> bool:
    """Build the tables once. Returns True if it built them, False if it was already done.

    A one-row marker table (schema_info) remembers the version built. On later starts the
    app sees the marker and skips everything. schema.sql only has CREATE ... IF NOT EXISTS,
    so even the first run never touches existing tables or data.
    Uses the direct (unpooled) Neon connection, which is the recommended one for table changes.
    """
    url = _setting("DATABASE_URL_UNPOOLED") or _url()
    with psycopg.connect(url) as conn, conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (SCHEMA_LOCK_ID,))
        conn.execute("CREATE TABLE IF NOT EXISTS schema_info (version INTEGER NOT NULL)")
        built = conn.execute("SELECT MAX(version) FROM schema_info").fetchone()[0] or 0
        if built >= SCHEMA_VERSION:
            return False
        conn.execute(SCHEMA_FILE.read_text())
        conn.execute("INSERT INTO schema_info (version) VALUES (%s)", (SCHEMA_VERSION,))
        return True


@contextmanager
def connect():
    with psycopg.connect(_url(), row_factory=dict_row) as conn:
        yield conn


def save_bill(result: BillResult) -> int:
    """Save a calculated bill. Re-saving the same month replaces it."""
    month = f"{result.bill_month}-01"
    with connect() as conn, conn.transaction():
        conn.execute("DELETE FROM bill WHERE bill_month = %s", (month,))
        bill_id = conn.execute(
            """INSERT INTO bill (bill_month, total_amount, main_units, rate, leftover,
                                 water_amount, water_split)
               VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
            (month, result.total_amount, result.main_units, result.rate,
             result.leftover, result.water_amount, result.water_split),
        ).fetchone()["id"]
        for pos, u in enumerate(result.users):
            conn.execute(
                """INSERT INTO bill_user (bill_id, position, name, prev_reading, curr_reading,
                                          units, energy_amount, shared_amount, water_amount,
                                          total_amount)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (bill_id, pos, u.name, u.prev_reading, u.curr_reading, u.units,
                 u.energy_amount, u.shared_amount, u.water_amount, u.total_amount),
            )
    return bill_id


def list_bills() -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """SELECT b.id, to_char(b.bill_month, 'YYYY-MM') AS bill_month,
                      b.total_amount, b.main_units, b.rate,
                      to_char(b.created_at, 'DD-MM-YYYY') AS saved_on,
                      COUNT(u.id) AS user_count
               FROM bill b LEFT JOIN bill_user u ON u.bill_id = b.id
               GROUP BY b.id ORDER BY b.bill_month DESC"""
        ).fetchall()


def get_bill(bill_id: int | None = None) -> dict | None:
    """Fetch one bill with its users. No id = the most recent month."""
    with connect() as conn:
        if bill_id is None:
            bill = conn.execute(
                "SELECT *, to_char(bill_month,'YYYY-MM') AS month FROM bill "
                "ORDER BY bill_month DESC LIMIT 1"
            ).fetchone()
        else:
            bill = conn.execute(
                "SELECT *, to_char(bill_month,'YYYY-MM') AS month FROM bill WHERE id = %s",
                (bill_id,),
            ).fetchone()
        if not bill:
            return None
        bill["users"] = conn.execute(
            "SELECT * FROM bill_user WHERE bill_id = %s ORDER BY position", (bill["id"],)
        ).fetchall()
        return bill


def history() -> list[dict]:
    """Every saved month (newest first), each with its users. Two queries, no per-month lookups."""
    with connect() as conn:
        bills = conn.execute(
            """SELECT *, to_char(bill_month, 'YYYY-MM') AS month,
                      to_char(created_at, 'DD-MM-YYYY') AS saved_on
               FROM bill ORDER BY bill_month DESC"""
        ).fetchall()
        users = conn.execute("SELECT * FROM bill_user ORDER BY bill_id, position").fetchall()
    by_bill: dict[int, list[dict]] = {}
    for u in users:
        by_bill.setdefault(u["bill_id"], []).append(u)
    for b in bills:
        b["users"] = by_bill.get(b["id"], [])
    return bills


def delete_bill(bill_id: int) -> bool:
    with connect() as conn:
        return conn.execute("DELETE FROM bill WHERE id = %s", (bill_id,)).rowcount > 0
