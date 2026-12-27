{{ config(meta={'interface': true, 'usage': 'descriptive'}) }}
-- Load, CTL and Form per day: descriptive only, never read by a decision (AD-26).
with load as (
    select day, sum(training_load) as load
    from {{ ref('silver_activity') }}
    where not source_deleted
    group by all
)

select
    coalesce(w.day, l.day) as day,
    l.load,
    w.ctl,
    w.ctl - w.atl as form
from {{ ref('silver_wellness') }} as w
full outer join load as l on w.day = l.day
