-- The streams of a run, latest fetch, as typed lists (AD-2): FC, distance, altitude,
-- GAP when intervals.icu computed it (ga_velocity).
select
    icu_activity_id,
    cast(raw -> 'time' as integer[]) as time_s,
    cast(raw -> 'distance' as double[]) as distance_m,
    cast(raw -> 'heartrate' as integer[]) as heartrate,
    cast(raw -> 'altitude' as double[]) as altitude_m,
    cast(raw -> 'fixed_altitude' as double[]) as fixed_altitude_m,
    cast(raw -> 'ga_velocity' as double[]) as gap_m_per_s,
    fetched_at
from {{ source('bronze', 'intervals__streams') }}
qualify row_number() over (partition by icu_activity_id order by fetched_at desc) = 1
