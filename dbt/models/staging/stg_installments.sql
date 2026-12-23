-- One row per scheduled installment. paid_on is null while it is unpaid.
select
    loan_id,
    number as installment_number,
    due_on,
    amount,
    paid_on
from {{ source('raw', 'installments') }}
