-- One row per loan, with clear names. No business rules here.
select
    id as loan_id,
    state,
    amount,
    annual_rate,
    term_months,
    disbursed_on
from {{ source('raw', 'loans') }}
