-- The state summary must account for every loan and every dollar in the raw table.
-- A test fails when it returns rows.
with expected as (

    select count(*) as loans, sum(amount) as total_amount
    from {{ source('raw', 'loans') }}

),

actual as (

    select sum(loans) as loans, sum(total_amount) as total_amount
    from {{ ref('delinquency_by_state') }}

)

select
    expected.loans as expected_loans,
    actual.loans as actual_loans,
    expected.total_amount as expected_amount,
    actual.total_amount as actual_amount
from expected
cross join actual
where actual.loans is null
    or expected.loans <> actual.loans
    or expected.total_amount <> actual.total_amount
