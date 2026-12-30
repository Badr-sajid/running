-- One row per run: the latest fetch wins (AD-15). Other sports are not read; one
-- stored by an older build stays in bronze and goes no further. An activity missing from a later
-- listing is kept, marked source_deleted. Excluded signals are never extracted (AD-26).
with latest as (
    select *
    from {{ source('bronze', 'intervals__activities') }}
    qualify row_number() over (partition by icu_activity_id order by fetched_at desc) = 1
),

absences as (
    select icu_activity_id, max(fetched_at) as absent_at
    from {{ source('bronze', 'intervals__activity_absences') }}
    group by all
)

select
    l.icu_activity_id,
    l.raw ->> 'type' as activity_type,
    cast(l.raw ->> 'start_date_local' as timestamp) as started_at,
    cast(cast(l.raw ->> 'start_date_local' as timestamp) as date) as day,
    cast(round(cast(l.raw ->> 'distance' as double)) as integer) as distance_m,
    cast(l.raw ->> 'moving_time' as integer) as moving_time_s,
    cast(l.raw ->> 'average_heartrate' as integer) as average_hr,
    cast(l.raw ->> 'gap' as double) as gap_m_per_s,
    l.raw ->> 'gap_model' as gap_model,
    cast(l.raw ->> 'average_weather_temp' as double) as weather_temp_c,
    cast(l.raw ->> 'icu_training_load' as integer) as training_load,
    coalesce(a.absent_at > l.fetched_at, false) as source_deleted,
    l.fetched_at
from latest as l
left join absences as a using (icu_activity_id)
where l.raw ->> 'type' in ('Run', 'TrailRun', 'VirtualRun')
