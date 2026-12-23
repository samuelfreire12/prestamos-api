-- One row per loan with its repayment progress and status on the as-of date.
{% set as_of = "cast('" ~ var('as_of_date') ~ "' as date)" %}

with installments as (

    select
        loan_id,
        amount,
        paid_on,
        case
            when paid_on is null and due_on < {{ as_of }}
                then {{ dbt.datediff('due_on', as_of, 'day') }}
            else 0
        end as days_overdue
    from {{ ref('stg_installments') }}

),

progress as (

    select
        loan_id,
        count(paid_on) as installments_paid,
        sum(case when days_overdue > 0 then 1 else 0 end) as installments_overdue,
        coalesce(sum(case when paid_on is not null then amount end), 0) as total_paid,
        -- The oldest unpaid installment decides how late the whole loan is.
        max(days_overdue) as days_past_due
    from installments
    group by loan_id

)

select
    loans.loan_id,
    loans.state,
    loans.amount,
    loans.annual_rate,
    loans.term_months,
    loans.disbursed_on,
    progress.installments_paid,
    progress.installments_overdue,
    progress.total_paid,
    progress.days_past_due,
    case
        when progress.installments_paid = loans.term_months then 'paid_off'
        when progress.days_past_due > {{ var('delinquency_days') }} then 'delinquent'
        when progress.days_past_due > 0 then 'late'
        else 'current'
    end as status
from {{ ref('stg_loans') }} as loans
inner join progress on progress.loan_id = loans.loan_id
