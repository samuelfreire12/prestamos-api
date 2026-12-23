# The pipeline running on Snowflake

These screenshots are from a run on December 23, 2026, on a Snowflake trial account. They stay here because the trial expires. The code to repeat the run is in this repository.

## 1. dbt built two views and two tables

![Snowflake object browser showing the LOANS database, the ANALYTICS schema, two tables and two views](snowflake-tables.png)

- **Views (`STG_LOANS`, `STG_INSTALLMENTS`)** only rename columns from the raw tables, so there is no reason to store them.
- **Tables (`FCT_LOANS`, `DELINQUENCY_BY_STATE`)** hold the business rules and the results that get published.

The code is in [`dbt/models`](../dbt/models).

## 2. The final table

![Query result with five states: Texas 10.4, Florida 8.0, California 5.3, Illinois 5.0 and New York 4.8 percent delinquent](snowflake-result.png)

`DELINQUENCY_BY_STATE` has one row per state. These are the numbers shown on the [live page](https://prestamos-api-0dfe.onrender.com): they are copied to PostgreSQL, and the API reads them from there.

## 3. What Snowflake executed

![Snowflake query history with successful queries run by the LOANS_BOT user on an extra-small warehouse](snowflake-history.png)

The newest query is at the top, so read it from the bottom up:

- **`select count(*) as failures`** is a dbt data test. It passes when it finds zero failing rows.
- **`with dbt_internal_unit_test_actual`** is the unit test for the delinquency rule: 30 days past due is late, 31 is delinquent. dbt runs it before it builds the table.
- **`create or replace transient table`** is dbt building a final table. Transient tables cost less to store because Snowflake keeps no fail-safe copy, and these can be rebuilt at any time.
- **The two `SELECT` queries at the top** read the final tables to publish them to PostgreSQL.

Two more details are visible:

- **User:** everything ran as `LOANS_BOT`, a service user that signs in with a key pair and can only use this project's database and warehouse.
- **Warehouse size:** everything ran on `X-Small`, the smallest size. No query on the screen took more than 1.5 seconds.

The whole dbt run, with 4 models and 20 tests, finished in 16 seconds with no errors.
