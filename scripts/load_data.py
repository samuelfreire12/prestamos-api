"""Creates the tables and fills them with synthetic loans.

Usage:  python -m scripts.load_data

WARNING: replaces everything in the `loans` and `installments` tables on every run.
"""

import random
from datetime import date, timedelta
from pathlib import Path

import psycopg

from app.config import DATABASE_URL

LOAN_COUNT = 500
# The data ends on this day. dbt measures delinquency against it (as_of_date in
# dbt/dbt_project.yml), not against today, so results do not drift over time.
AS_OF_DATE = date(2026, 12, 1)
STATES = ["CA", "TX", "FL", "NY", "IL"]
SCHEMA = Path(__file__).parent.parent / "sql" / "schema.sql"


def generate(count: int = LOAN_COUNT):
    rng = random.Random(42)  # fixed seed: the data is always the same
    loans, installments = [], []

    for loan_id in range(1, count + 1):
        amount = rng.randrange(500, 10_001, 100)
        annual_rate = round(rng.uniform(12, 36), 2)
        term = rng.choice([6, 12, 18, 24])
        disbursed_on = date(2025, 1, 1) + timedelta(days=rng.randrange(640))
        loans.append((loan_id, rng.choice(STATES), amount, annual_rate, term, disbursed_on))

        # Fixed monthly payment (standard amortization formula)
        monthly_rate = annual_rate / 100 / 12
        payment = round(amount * monthly_rate / (1 - (1 + monthly_rate) ** -term), 2)

        # About 12% of borrowers stop paying at some point
        stops_at = rng.randint(2, term) if rng.random() < 0.12 else None

        for number in range(1, term + 1):
            due_on = disbursed_on + timedelta(days=30 * number)
            paid_on = None
            if stops_at is None or number < stops_at:
                candidate = due_on + timedelta(days=rng.choice([-2, -1, 0, 0, 0, 3, 10]))
                paid_on = candidate if candidate <= AS_OF_DATE else None
            installments.append((loan_id, number, due_on, payment, paid_on))

    return loans, installments


def main():
    loans, installments = generate()
    # Everything runs in one transaction: if a step fails, nothing is half-loaded.
    with psycopg.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        cur.execute(SCHEMA.read_text(encoding="utf-8"))
        with cur.copy("COPY loans FROM STDIN") as copy:
            for row in loans:
                copy.write_row(row)
        with cur.copy("COPY installments FROM STDIN") as copy:
            for row in installments:
                copy.write_row(row)
    print(f"Done: {len(loans)} loans and {len(installments)} installments.")


if __name__ == "__main__":
    main()
