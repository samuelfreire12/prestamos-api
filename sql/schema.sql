-- Minimal model: one loan has many installments.
CREATE TABLE IF NOT EXISTS loans (
    id            INTEGER PRIMARY KEY,
    state         CHAR(2)        NOT NULL,
    amount        NUMERIC(10, 2) NOT NULL CHECK (amount > 0),
    annual_rate   NUMERIC(5, 2)  NOT NULL CHECK (annual_rate >= 0),
    term_months   SMALLINT       NOT NULL CHECK (term_months > 0),
    disbursed_on  DATE           NOT NULL
);

CREATE TABLE IF NOT EXISTS installments (
    loan_id       INTEGER        NOT NULL REFERENCES loans (id),
    number        SMALLINT       NOT NULL CHECK (number > 0),
    due_on        DATE           NOT NULL,
    amount        NUMERIC(10, 2) NOT NULL CHECK (amount > 0),
    paid_on       DATE,          -- NULL = not paid yet
    PRIMARY KEY (loan_id, number)
);

CREATE INDEX IF NOT EXISTS idx_loans_state ON loans (state, id);

-- Emptied, not dropped: the dbt views depend on these tables.
TRUNCATE loans, installments;
