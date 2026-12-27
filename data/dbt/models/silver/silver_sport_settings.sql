-- The latest run settings: HR zones, LTHR, GAP model. The pace threshold and pace
-- zones of intervals.icu are never read (AD-27).
select
    cast(raw -> 'hr_zones' as integer[]) as hr_zone_bounds,
    cast(raw ->> 'lthr' as integer) as lthr,
    raw ->> 'gap_model' as gap_model,
    fetched_at
from {{ source('bronze', 'intervals__sport_settings') }}
qualify row_number() over (order by fetched_at desc) = 1
