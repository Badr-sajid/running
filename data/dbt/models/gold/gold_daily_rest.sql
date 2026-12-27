{{ config(meta={'interface': true, 'usage': 'decision'}) }}
-- Resting HR and sleep duration per day; a day without a measure stays empty.
select day, resting_hr, sleep_s
from {{ ref('silver_wellness') }}
