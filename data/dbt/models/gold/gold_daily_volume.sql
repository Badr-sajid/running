-- Daily series: number of runs and distance per local day.
select
    cast(started_at as date) as day,
    count(*) as runs,
    sum(distance_m) as distance_m
from {{ ref('silver_activity') }}
group by all
