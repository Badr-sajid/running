-- Best effort per stream fetch and distance, in real time and in GAP (AD-3): the
-- costly part of gold_best_effort. Incremental: a build only computes the streams
-- fetched since the last one, and replaces the rows of a run fetched again.
{{ config(materialized='incremental', unique_key='icu_activity_id',
          incremental_strategy='delete+insert') }}
with streams as (
    select *
    from {{ ref('silver_stream') }}
    where time_s is not null and distance_m is not null
    {% if is_incremental() %}
        and fetched_at > (select coalesce(max(fetched_at), '-infinity') from {{ this }})
    {% endif %}
),

samples as (
    select
        icu_activity_id,
        fetched_at,
        gap_m_per_s is not null as has_gap,
        unnest(time_s) as t,
        unnest(distance_m) as d,
        unnest(coalesce(gap_m_per_s, [])) as g
    from streams
),

steps as (
    select
        *,
        coalesce(t - lag(t) over (partition by icu_activity_id order by t), 0) as dt
    from samples
    where t is not null and d is not null
),

points as (
    -- gd: distance covered at GAP speed, the GAP counterpart of d.
    select
        *,
        sum(coalesce(g, 0) * dt) over (
            partition by icu_activity_id order by t rows unbounded preceding
        ) as gd,
        max(d) over (partition by icu_activity_id) as run_m
    from steps
),

targets as (
    select * from (values (400), (800), (1000), (1609), (3000), (5000), (10000), (21097), (42195))
        as v (distance_m)
),

starts as (
    select p.icu_activity_id, p.fetched_at, p.has_gap, p.t, p.d, p.gd, x.distance_m
    from points as p
    cross join targets as x
    where p.d + x.distance_m <= p.run_m
),

real_time as (
    select s.icu_activity_id, s.fetched_at, s.distance_m, 'real' as basis, min(e.t - s.t) as time_s
    from starts as s
    asof join points as e
        on s.icu_activity_id = e.icu_activity_id and s.d + s.distance_m <= e.d
    group by all
),

gap_time as (
    select s.icu_activity_id, s.fetched_at, s.distance_m, 'gap' as basis, min(e.t - s.t) as time_s
    from starts as s
    asof join points as e
        on s.icu_activity_id = e.icu_activity_id and s.gd + s.distance_m <= e.gd
    where s.has_gap
    group by all
)

select * from real_time
union all
select * from gap_time
