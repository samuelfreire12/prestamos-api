"""Loans API: read-only endpoints over a synthetic loan portfolio.

The `analytics` tables are built and tested by dbt (see the dbt folder).
"""

from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path as FilePath
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.responses import FileResponse
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from app.config import DATABASE_URL

HOME_PAGE = FilePath(__file__).parent / "static" / "index.html"
MAX_ID = 2_147_483_647  # largest value a PostgreSQL INTEGER can hold

# The pool reuses connections. "check" discards the ones Neon closed while asleep.
pool = ConnectionPool(
    DATABASE_URL,
    min_size=0,
    max_size=5,
    open=False,
    check=ConnectionPool.check_connection,
    kwargs={"row_factory": dict_row},
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(
    title="Loans API",
    description="Portfolio project. All loans are synthetic.",
    version="0.3.0",
    lifespan=lifespan,
)


# --- Response models (FastAPI validates and documents them) ---


class Loan(BaseModel):
    id: int
    state: str
    amount: float
    annual_rate: float
    term_months: int
    disbursed_on: date


class LoanDetail(Loan):
    installments_paid: int
    installments_overdue: int
    total_paid: float
    days_past_due: int
    status: Literal["paid_off", "delinquent", "late", "current"]


class StateSummary(BaseModel):
    state: str
    loans: int
    total_amount: float
    delinquent_loans: int
    delinquency_rate: float


# --- Endpoints ---


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(HOME_PAGE)


@app.get("/health")
def health():
    """Check that the API is up and can reach the database."""
    with pool.connection() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/loans")
def list_loans(
    state: Annotated[str | None, Query(pattern="^[A-Z]{2}$", examples=["CA"])] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    after_id: Annotated[int, Query(ge=0, le=MAX_ID)] = 0,
) -> list[Loan]:
    """List loans page by page. For the next page, send the last id as `after_id`."""
    sql = """
        SELECT *
        FROM loans
        WHERE id > %(after_id)s
          AND (%(state)s::text IS NULL OR state = %(state)s)
        ORDER BY id
        LIMIT %(limit)s
    """
    params = {"state": state, "limit": limit, "after_id": after_id}
    with pool.connection() as conn:
        return conn.execute(sql, params).fetchall()


@app.get("/loans/{loan_id}")
def get_loan(loan_id: Annotated[int, Path(ge=1, le=MAX_ID)]) -> LoanDetail:
    """Return one loan and its repayment progress."""
    sql = """
        SELECT loan_id AS id, state, amount, annual_rate, term_months, disbursed_on,
               installments_paid, installments_overdue, total_paid, days_past_due, status
        FROM analytics.fct_loans
        WHERE loan_id = %s
    """
    with pool.connection() as conn:
        row = conn.execute(sql, (loan_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Loan not found")
    return row


@app.get("/summary")
def summary() -> list[StateSummary]:
    """Portfolio by state. Delinquent = an unpaid installment more than 30 days late."""
    sql = """
        SELECT state, loans, total_amount, delinquent_loans, delinquency_rate
        FROM analytics.delinquency_by_state
        ORDER BY delinquency_rate DESC, state
    """
    with pool.connection() as conn:
        return conn.execute(sql).fetchall()
