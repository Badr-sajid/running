{{ config(meta={'interface': true, 'usage': 'decision'}) }}
-- The streams of a run still in intervals.icu, for its graph (story 4.17): time,
-- distance, HR and GAP as intervals.icu measured them, nothing derived (AD-3).
select
    s.icu_activity_id,
    s.time_s,
    s.distance_m,
    s.heartrate,
    s.gap_m_per_s
from {{ ref('silver_stream') }} as s
inner join {{ ref('silver_activity') }} as a using (icu_activity_id)
where not a.source_deleted
