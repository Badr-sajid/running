import { readReview } from '../data/plans'
import { useResource } from '../data/useResource'
import { dayMonthYear, distanceName, km, raceTime } from '../format'
import { useNavigation } from '../shell/navigation'
import BackLink from '../ui/BackLink'
import ScreenTitle from '../ui/ScreenTitle'
import Spoken from '../ui/Spoken'

type Props = { planId: string; onBack: () => void; backLabel: string }

const FEELINGS = [
  ['easy', '😌 facile'],
  ['normal', '😐 normal'],
  ['hard', '🥵 dur'],
] as const

// The Bilan of a Plan (story 5.4, UX-DR28): counted by the app, never written by AI.
export default function ReviewScreen({ planId, onBack, backLabel }: Props) {
  const { push } = useNavigation()
  const screen = useResource(`review:${planId}`, () => readReview(planId))
  const r = screen.data?.review
  return (
    <>
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>Bilan de ton plan</ScreenTitle>
      </div>
      {screen.data && !r && (
        <section className="section">
          <p className="body">Donne d’abord ton Ressenti sur ces Courses : ton Bilan se calcule ensuite.</p>
          <ul className="list">
            {screen.data.pending.map((id) => (
              <li key={id}>
                <button type="button" className="list-row" onClick={() => push(`run:${id}`)}>
                  <span className="list-row__label">Course à compléter</span>
                  <span className="list-row__chevron" aria-hidden="true">
                    ›
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {r && (
        <>
          <p className="meta">
            Du {dayMonthYear(r.first_day)} au {dayMonthYear(r.last_day)} ·{' '}
            {r.ended === 'finished' ? 'Plan terminé' : 'Plan arrêté'}
          </p>
          {r.partial && (
            <p className="banner banner--warning">
              <span aria-hidden="true">⚠️ </span>
              intervals.icu ne répondait pas : ce Bilan porte sur les Courses reçues.
            </p>
          )}
          <section className="section" aria-labelledby="review-chrono">
            <h2 id="review-chrono" className="section-label">
              Chrono · {distanceName(r.goal_distance_m)}
            </h2>
            <p className="figure-main">
              <span className="figure-main__value">
                {r.chrono_s !== null ? <Spoken said={raceTime(r.chrono_s)} /> : 'pas de chrono'}
              </span>
              <span className="list-row__sub">
                {' visé '}
                <Spoken said={raceTime(r.goal_time_s)} />
              </span>
            </p>
          </section>
          <section className="section" aria-labelledby="review-figures">
            <h2 id="review-figures" className="section-label">
              Ton plan en chiffres
            </h2>
            <ul className="list">
              <Line label="Volume" value={`${km(r.done_m)} sur ${km(r.planned_m)} prévus`} />
              <Line
                label="Séances"
                value={`${r.sessions_done} réalisées sur ${r.sessions_planned}, ${r.sessions_missed} manquées`}
              />
              <Line
                label="Conformité"
                value={
                  r.compliance_pct !== null
                    ? `${r.compliance_pct} % en moyenne sur ${r.evaluated} Séances` +
                      (r.not_evaluable ? `, ${r.not_evaluable} non évaluables à part` : '')
                    : 'aucune Séance évaluée'
                }
              />
              {r.ctl_start !== null && r.ctl_end !== null && (
                <Line
                  label="Forme de fond (CTL)"
                  value={`${Math.round(r.ctl_start)} → ${Math.round(r.ctl_end)}`}
                  tag="indicative"
                />
              )}
              <Line label="Ressentis" value={FEELINGS.map(([k, w]) => `${r.feelings[k] ?? 0} ${w}`).join(' · ')} />
            </ul>
          </section>
          {r.records.length > 0 && (
            <section className="section" aria-labelledby="review-records">
              <h2 id="review-records" className="section-label">
                Records
              </h2>
              <ul className="list">
                {r.records.map((e) => (
                  <li key={e.distance_m} className="list-row">
                    <span className="list-row__label">{distanceName(e.distance_m)}</span>
                    <span className="list-row__sub">
                      <Spoken said={raceTime(e.time_s)} /> · {dayMonthYear(e.day)}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {r.cancelled.length > 0 && (
            <section className="section" aria-labelledby="review-cancelled">
              <h2 id="review-cancelled" className="section-label">
                Séances annulées
              </h2>
              <ul className="list">
                {r.cancelled.map((c) => (
                  <li key={`${c.day}-${c.name}`} className="list-row">
                    <span className="list-row__label">{c.name}</span>
                    <span className="list-row__sub">
                      {dayMonthYear(c.day)} · {c.reason}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {r.free_runs.length > 0 && (
            <section className="section" aria-labelledby="review-free">
              <h2 id="review-free" className="section-label">
                Courses libres
              </h2>
              <ul className="list">
                {r.free_runs.map((f) => (
                  <li key={f.icu_activity_id} className="list-row">
                    <span className="list-row__label">{km(f.distance_m)}</span>
                    <span className="list-row__sub">{dayMonthYear(f.day)}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </>
  )
}

function Line({ label, value, tag }: { label: string; value: string; tag?: string }) {
  return (
    <li className="list-row">
      <span className="list-row__label">
        {label}
        {tag && <span className="tag"> · {tag}</span>}
      </span>
      <span className="list-row__sub">{value}</span>
    </li>
  )
}
