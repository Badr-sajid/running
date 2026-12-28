-- The laps of a run (intervals.icu `icu_intervals`), fetched with its streams, latest
-- fetch kept (AD-2). Indexes point into the streams of the same fetch.
with latest as (
    select icu_activity_id, raw
    from {{ source('bronze', 'intervals__streams') }}
    where json_type(raw -> 'laps') = 'ARRAY'
    qualify row_number() over (partition by icu_activity_id order by fetched_at desc) = 1
),

numbered as (
    select
        icu_activity_id,
        raw,
        unnest(range(cast(json_array_length(raw -> 'laps') as integer))) as lap_index
    from latest
),

laps as (
    select icu_activity_id, lap_index, raw -> 'laps' -> lap_index as lap
    from numbered
)

select
    icu_activity_id,
    lap_index,
    cast(lap ->> 'start_index' as integer) as start_index,
    cast(lap ->> 'end_index' as integer) as end_index,
    cast(lap ->> 'moving_time' as integer) as moving_time_s,
    cast(lap ->> 'distance' as double) as distance_m,
    cast(lap ->> 'average_heartrate' as integer) as average_hr,
    cast(lap ->> 'gap' as double) as gap_m_per_s
from laps
