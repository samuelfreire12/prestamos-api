"""Loans API: read-only endpoints over a synthetic loan portfolio."""

from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.responses import FileResponse
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from app.config import AS_OF_DATE, DATABASE_URL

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
    version="0.2.0",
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
        SELECT l.*,
               COUNT(i.paid_on) AS installments_paid,
               COUNT(*) FILTER (
                   WHERE i.paid_on IS NULL AND i.due_on < %(as_of)s
               ) AS installments_overdue,
               COALESCE(SUM(i.amount) FILTER (WHERE i.paid_on IS NOT NULL), 0)
                   AS total_paid
        FROM loans l
        JOIN installments i ON i.loan_id = l.id
        WHERE l.id = %(id)s
        GROUP BY l.id
    """
    with pool.connection() as conn:
        row = conn.execute(sql, {"id": loan_id, "as_of": AS_OF_DATE}).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Loan not found")
    return row


@app.get("/summary")
def summary() -> list[StateSummary]:
    """Portfolio by state. Delinquent = an unpaid installment more than 30 days late."""
    sql = """
        WITH delinquent AS (
            SELECT DISTINCT loan_id
            FROM installments
            WHERE paid_on IS NULL
              AND due_on < %(as_of)s::date - 30
        )
        SELECT l.state,
               COUNT(*)         AS loans,
               SUM(l.amount)    AS total_amount,
               COUNT(d.loan_id) AS delinquent_loans,
               ROUND(100.0 * COUNT(d.loan_id) / COUNT(*), 1) AS delinquency_rate
        FROM loans l
        LEFT JOIN delinquent d ON d.loan_id = l.id
        GROUP BY l.state
        ORDER BY delinquency_rate DESC, l.state
    """
    with pool.connection() as conn:
        return conn.execute(sql, {"as_of": AS_OF_DATE}).fetchall()
