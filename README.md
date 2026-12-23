# Loans API

[![tests](https://github.com/samuelfreire12/prestamos-api/actions/workflows/tests.yml/badge.svg)](https://github.com/samuelfreire12/prestamos-api/actions/workflows/tests.yml)

A read-only API and a small web page over a **synthetic** loan portfolio, built with PostgreSQL, dbt and FastAPI.

**[Live demo](https://prestamos-api-0dfe.onrender.com)** | **[API docs](https://prestamos-api-0dfe.onrender.com/docs)**

The demo runs on a free plan. If nobody has visited in a while, it takes about a minute to wake up.

```
Python loader ──> raw tables ──> dbt models and tests ──> FastAPI ──> Browser
                 └────────── Neon (PostgreSQL) ──────┘    (Render)

Every push to GitHub is tested, and Render deploys it.
```

## Endpoints

| Path | Returns |
|---|---|
| `/` | Web page with delinquency by state |
| `/docs` | Interactive documentation |
| `/health` | Whether the API and the database respond |
| `/loans` | Paginated list, with an optional state filter |
| `/loans/{loan_id}` | One loan and its repayment progress |
| `/summary` | Portfolio and delinquency by state |

## Data models

| Layer | Model | Grain |
|---|---|---|
| Staging | `stg_loans` | One row per loan |
| Staging | `stg_installments` | One row per scheduled installment |
| Mart | `fct_loans` | One row per loan, with repayment progress and status |
| Mart | `delinquency_by_state` | One row per state |

A loan is **delinquent** when its oldest unpaid installment is more than 30 days past due. A unit test covers that boundary: day 30 is late, day 31 is delinquent. Other tests check keys, relationships and accepted values, and that no loan or dollar is lost between the raw tables and the summary.

## Technical decisions

- **Business rules live in dbt, not in the API:** the definition of delinquency exists once, documented and tested.
- **Keyset pagination instead of `OFFSET`:** the last page costs the same as the first.
- **Parameterized queries:** visitor input is never concatenated into SQL, which prevents injection.
- **Connection pool with health checks:** Neon sleeps when idle and closes connections; the pool discards them and opens new ones.
- **Fixed as-of date:** delinquency is measured on December 1, 2026, so results do not drift over time.
- **Tests against a real PostgreSQL:** GitHub Actions starts a temporary database on every push.

## Run it locally

You need Python 3.10 or later and a PostgreSQL database (Neon's free plan works).

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dbt.txt
cp .env.example .env                 # then write your DATABASE_URL in .env

python -m scripts.load_data          # creates and fills the raw tables (replaces their data)
python -m scripts.run_dbt build      # builds and tests the models
pytest
uvicorn app.main:app --reload        # open http://127.0.0.1:8000
```
