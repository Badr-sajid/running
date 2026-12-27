{{ config(meta={'interface': true, 'usage': 'decision'}) }}
-- HR zones of intervals.icu for running (AD-8): the upper bound of each zone, in bpm.
select hr_zone_bounds, lthr, gap_model
from {{ ref('silver_sport_settings') }}
