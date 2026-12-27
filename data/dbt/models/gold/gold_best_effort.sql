{{ config(meta={'interface': true, 'usage': 'decision'}) }}
-- Best effort per run and distance, in real time and in GAP (AD-3). Facts only: the
-- distances are a fixed list, the windows and the choice of distances belong to the
-- domain (AD-11). A run without GAP has no GAP row; the app never computes a GAP.
-- Computed in silver_best_effort; here, only the runs still in intervals.icu.
select e.icu_activity_id, r.day, e.distance_m, e.basis, e.time_s
from {{ ref('silver_best_effort') }} as e
inner join {{ ref('silver_activity') }} as r using (icu_activity_id)
where r.activity_type in ('Run', 'TrailRun', 'VirtualRun') and not r.source_deleted
