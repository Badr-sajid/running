{{ config(meta={'interface': true, 'usage': 'decision'}) }}
-- One row per lap of a run still in intervals.icu, with its own slice of the HR and
-- time streams (AD-3: streams cut by lap, no zone, no parameter). The domain judges
-- each Bloc on these facts (AD-22).
select
    l.icu_activity_id,
    l.lap_index,
    l.moving_time_s,
    l.distance_m,
    l.average_hr,
    l.gap_m_per_s,
    list_slice(s.heartrate, l.start_index + 1, l.end_index) as heartrate,
    list_slice(s.time_s, l.start_index + 1, l.end_index) as time_s
from {{ ref('silver_lap') }} as l
inner join {{ ref('silver_activity') }} as a using (icu_activity_id)
left join {{ ref('silver_stream') }} as s using (icu_activity_id)
where not a.source_deleted
