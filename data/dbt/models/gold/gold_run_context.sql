{{ config(meta={'interface': true, 'usage': 'descriptive'}) }}
-- Context of a run, shown but never used to decide: temperature and load (AD-26).
select
    icu_activity_id,
    weather_temp_c,
    training_load
from {{ ref('silver_activity') }}
where activity_type in ('Run', 'TrailRun', 'VirtualRun')
