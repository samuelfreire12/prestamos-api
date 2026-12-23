"""Moves the loan data through Snowflake.

Usage, in this order:
    python -m scripts.snowflake_pipeline setup      print the one-time setup SQL
    python -m scripts.snowflake_pipeline load       load the raw tables into Snowflake
    python -m scripts.run_dbt build --target snowflake
    python -m scripts.snowflake_pipeline publish    copy the final tables to PostgreSQL
    python -m scripts.snowflake_pipeline usage      show how many credits were used
"""

import csv
import os
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

import psycopg

from app.config import DATABASE_URL
from scripts.load_data import generate

SETUP_SQL = Path(__file__).parent.parent / "sql" / "snowflake_setup.sql"
# Outside the project folder, so it can never be committed by accident.
PRIVATE_KEY = Path.home() / ".loans-api" / "snowflake_key.p8"

RAW_TABLES = {
    "loans": """
        id INTEGER, state VARCHAR(2), amount NUMBER(10, 2), annual_rate NUMBER(5, 2),
        term_months INTEGER, disbursed_on DATE""",
    "installments": """
        loan_id INTEGER, number INTEGER, due_on DATE, amount NUMBER(10, 2), paid_on DATE""",
}

# Tables the API reads, with their columns.
PUBLISHED_TABLES = {
    "fct_loans": [
        "loan_id", "state", "amount", "annual_rate", "term_months", "disbursed_on",
        "installments_paid", "installments_overdue", "total_paid", "days_past_due", "status",
    ],
    "delinquency_by_state": [
        "state", "loans", "total_amount", "delinquent_loans", "delinquency_rate",
    ],
}


def connect():
    import snowflake.connector

    account = os.environ.get("SNOWFLAKE_ACCOUNT", "")
    if not account:
        sys.exit("SNOWFLAKE_ACCOUNT is missing in .env. The setup SQL shows its value at the end.")
    if not PRIVATE_KEY.exists():
        sys.exit("There is no key yet. Run: python -m scripts.snowflake_pipeline setup")
    return snowflake.connector.connect(
        account=account,
        user="LOANS_BOT",
        private_key_file=str(PRIVATE_KEY),
        role="LOANS_ROLE",
        warehouse="LOANS_WH",
        database="LOANS",
        schema="PUBLIC",
        enable_server_session_keep_alive_auto_detection=False,
    )


def setup():
    """Create the key pair if needed and print the setup SQL with the public key in it."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    if PRIVATE_KEY.exists():
        key = serialization.load_pem_private_key(PRIVATE_KEY.read_bytes(), password=None)
    else:
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pem = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        PRIVATE_KEY.parent.mkdir(mode=0o700, exist_ok=True)
        # Only your user can read the file, from the moment it is created.
        with os.fdopen(os.open(PRIVATE_KEY, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(pem)

    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    public_key = "".join(public_pem.decode().splitlines()[1:-1])
    print(SETUP_SQL.read_text(encoding="utf-8").replace("<PUBLIC_KEY>", public_key))


def load():
    """Load the raw tables with PUT and COPY INTO, the way bulk loads work in Snowflake."""
    data = dict(zip(RAW_TABLES, generate()))
    with connect() as conn, conn.cursor() as cur, tempfile.TemporaryDirectory() as folder:
        for table, columns in RAW_TABLES.items():
            path = Path(folder) / f"{table}.csv"
            with path.open("w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows(data[table])

            cur.execute(f"CREATE OR REPLACE TABLE {table} ({columns})")
            cur.execute(f"PUT 'file://{path.as_posix()}' @%{table} OVERWRITE = TRUE")
            cur.execute(f"COPY INTO {table} FROM @%{table} FILE_FORMAT = (TYPE = CSV) PURGE = TRUE")

            loaded = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            if loaded != len(data[table]):
                sys.exit(f"{table}: expected {len(data[table])} rows, but Snowflake has {loaded}.")
            print(f"{table}: {loaded} rows loaded into Snowflake.")


def comparable(rows):
    """Make rows from both databases comparable: 100 and 100.00 are the same number."""
    return {
        tuple(Decimal(str(v)).normalize() if isinstance(v, (int, float, Decimal)) else v for v in row)
        for row in rows
    }


def publish():
    """Copy the final tables from Snowflake to PostgreSQL, where the API reads them."""
    with connect() as source, source.cursor() as cur:
        tables = {
            name: cur.execute(f"SELECT {', '.join(columns)} FROM ANALYTICS.{name}").fetchall()
            for name, columns in PUBLISHED_TABLES.items()
        }

    for name, rows in tables.items():
        if not rows:
            sys.exit(f"{name} is empty in Snowflake. Nothing was published.")

    # One transaction: visitors see the old tables or the new ones, never a mix.
    with psycopg.connect(DATABASE_URL) as target, target.cursor() as cur:
        for name, rows in tables.items():
            columns = ", ".join(PUBLISHED_TABLES[name])
            before = cur.execute(f"SELECT {columns} FROM analytics.{name}").fetchall()
            changed = len(comparable(rows) - comparable(before))
            cur.execute(f"TRUNCATE analytics.{name}")
            with cur.copy(f"COPY analytics.{name} ({columns}) FROM STDIN") as copy:
                for row in rows:
                    copy.write_row(row)
            print(f"{name}: {len(rows)} rows published, {changed} different from before.")


def usage():
    """Show credits used against the spending limit. This query does not start a warehouse."""
    import snowflake.connector

    with connect() as conn, conn.cursor(snowflake.connector.DictCursor) as cur:
        monitors = cur.execute("SHOW RESOURCE MONITORS LIKE 'LOANS_LIMIT'").fetchall()
    if not monitors:
        sys.exit("The LOANS_LIMIT monitor was not found. Check that the setup SQL ran completely.")
    m = monitors[0]
    print(f"Credits used: {m['used_credits']} of {m['credit_quota']} (warehouses stop at 90%).")


COMMANDS = {"setup": setup, "load": load, "publish": publish, "usage": usage}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        sys.exit(__doc__)
    COMMANDS[sys.argv[1]]()
