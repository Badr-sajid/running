-- One row per day, latest fetch: resting HR, sleep duration, CTL and ATL only.
-- HRV, VO2max, sleep scores and the rest stay in bronze (AD-26).
select
    cast(day as date) as day,
    cast(raw ->> 'restingHR' as integer) as resting_hr,
    cast(raw ->> 'sleepSecs' as integer) as sleep_s,
    cast(raw ->> 'ctl' as double) as ctl,
    cast(raw ->> 'atl' as double) as atl,
    fetched_at
from {{ source('bronze', 'intervals__wellness') }}
qualify row_number() over (partition by day order by fetched_at desc) = 1
