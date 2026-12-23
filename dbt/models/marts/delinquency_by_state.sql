-- One row per state. This is what GET /summary returns.
with by_state as (

    select
        state,
        count(*) as loans,
        sum(amount) as total_amount,
        sum(case when status = 'delinquent' then 1 else 0 end) as delinquent_loans
    from {{ ref('fct_loans') }}
    group by state

)

select
    state,
    loans,
    total_amount,
    delinquent_loans,
    round(100.0 * delinquent_loans / loans, 1) as delinquency_rate
from by_state
