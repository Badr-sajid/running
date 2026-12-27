{{ config(meta={'interface': false}) }}
-- Daily series: number of runs and distance per local day.
select
    day,
    count(*) as runs,
    sum(distance_m) as distance_m
from {{ ref('silver_activity') }}
where activity_type in ('Run', 'TrailRun', 'VirtualRun') and not source_deleted
group by all
