-- One row per activity: the latest fetch wins (AD-15).
select
    icu_activity_id,
    cast(raw ->> 'start_date_local' as timestamp) as started_at,
    cast(raw ->> 'distance' as integer) as distance_m,
    cast(raw ->> 'moving_time' as integer) as moving_time_s,
    cast(raw ->> 'average_heartrate' as integer) as average_hr,
    fetched_at
from {{ source('bronze', 'intervals__activities') }}
qualify row_number() over (partition by icu_activity_id order by fetched_at desc) = 1
