{{ config(meta={'interface': true, 'usage': 'decision'}) }}
-- One row per run, with what a decision may use (AD-26).
select
    a.icu_activity_id,
    a.started_at,
    a.day,
    a.distance_m,
    a.moving_time_s,
    a.average_hr,
    a.gap_m_per_s,
    a.gap_model,
    s.icu_activity_id is not null as has_streams,
    a.source_deleted
from {{ ref('silver_activity') }} as a
left join {{ ref('silver_stream') }} as s using (icu_activity_id)
where a.activity_type in ('Run', 'TrailRun', 'VirtualRun')
