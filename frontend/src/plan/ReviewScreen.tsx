import type { ReactNode } from 'react'
import type { ReviewOut } from '../api'
import { readPlanHistory, readReview } from '../data/plans'
import { useResource } from '../data/useResource'
import { dayMonthYear, dayMonthYearLong, distanceName, km, raceTime } from '../format'
import { useNavigation } from '../shell/navigation'
import BackLink from '../ui/BackLink'
import ListRow from '../ui/ListRow'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'
import Spoken from '../ui/Spoken'

type Props = { planId: string; onBack: () => void; backLabel: string }

const FEELINGS = [
  ['easy', '😌', 'facile'],
  ['normal', '😐', 'normal'],
  ['hard', '🥵', 'dur'],
] as const

// The Bilan of a Plan (story 5.4, UX-DR28): counted by the app, never written by AI.
export default function ReviewScreen({ planId, onBack, backLabel }: Props) {
  const { push } = useNavigation()
  const screen = useResource(`review:${planId}`, () => readReview(planId))
  const r = screen.data?.review
  const past = useResource('plan-history', readPlanHistory)
  return (
    <>
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <div className="row-between">
          <ScreenTitle>Bilan de ton plan</ScreenTitle>
          {r && <span className="badge">{r.ended === 'finished' ? 'terminé' : 'annulé'}</span>}
        </div>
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
      {r && <Figures r={r} />}
      {r && (
        <>
          <ul className="list">
            <ListRow
              label="Historique"
              value={past.data ? `${past.data.length} plan${past.data.length > 1 ? 's' : ''}` : undefined}
              onPress={() => push('plan/history')}
            />
          </ul>
          <PrimaryButton onPress={() => push('goal')}>Définir un nouvel objectif</PrimaryButton>
          <p className="disabled-reason">Ton prochain plan partira de ce bilan.</p>
        </>
      )}
    </>
  )
}

function Tile({ label, children }: { label: string; children: ReactNode }) {
  return (
    <li className="metric-tile">
      <span>{label}</span>
      <strong>{children}</strong>
    </li>
  )
}

function Figures({ r }: { r: ReviewOut }) {
  const weeks = Math.round((Date.parse(r.last_day) - Date.parse(r.first_day)) / (7 * 86_400_000)) || 1
  const reasons = [...new Set(r.cancelled.map((c) => c.reason.replace(/\.$/, '').toLowerCase()))]
  const ctlUp = r.ctl_start !== null && r.ctl_end !== null ? Math.round(r.ctl_end) - Math.round(r.ctl_start) : null
  const meta = [
    distanceName(r.goal_distance_m),
    dayMonthYearLong(r.last_day),
    raceTime(r.goal_time_s).text,
    `${dayMonthYear(r.first_day)} – ${dayMonthYearLong(r.last_day)}`,
    `${weeks} semaine${weeks > 1 ? 's' : ''}`,
  ].join(' · ')
  return (
    <>
      <p className="meta">{meta}</p>
      {r.partial && (
        <p className="banner banner--warning">
          <span aria-hidden="true">⚠️ </span>
          intervals.icu ne répondait pas : ce Bilan porte sur les Courses reçues.
        </p>
      )}
      {r.race && (
        <section className="section" aria-labelledby="review-chrono">
          <h2 id="review-chrono" className="section-label">
            Chrono · {distanceName(r.goal_distance_m)}
          </h2>
          <p className="metric-xl">
            {r.chrono_s !== null ? <Spoken said={raceTime(r.chrono_s)} /> : 'pas de chrono'}
            <small>
              visé <Spoken said={raceTime(r.goal_time_s)} />
            </small>
          </p>
        </section>
      )}
      <section className="section" aria-labelledby="review-volume">
        <h2 id="review-volume" className="section-label">
          Volume
        </h2>
        <div>
          <p className="metric-xl">
            {Math.round(r.done_m / 1000)}
            <small>km réalisés</small>
          </p>
          <p className="body-sm">
            sur {km(r.planned_m)} prévus
            {r.planned_m > 0 && ` · ${Math.round((100 * r.done_m) / r.planned_m)} % du volume`}
          </p>
        </div>
        <ul className="metric-tiles">
          <Tile label="Séances réalisées">
            {r.sessions_done} <small>/ {r.sessions_planned}</small>
          </Tile>
          <Tile label="Séances manquées">{r.sessions_missed}</Tile>
        </ul>
        {r.cancelled.length > 0 && (
          <p className="body-sm">
            {r.cancelled.length} séance{r.cancelled.length > 1 ? 's' : ''} annulée{r.cancelled.length > 1 ? 's' : ''} ({reasons.join(', ')}).
          </p>
        )}
      </section>
      <section className="section" aria-labelledby="review-compliance">
        <h2 id="review-compliance" className="section-label">
          Conformité
        </h2>
        {r.compliance_pct !== null ? (
          <div>
            <p className="metric-xl">
              {r.compliance_pct}
              <small>% de moyenne</small>
            </p>
            <p className="body-sm">
              sur {r.evaluated} séance{r.evaluated > 1 ? 's' : ''} évaluée{r.evaluated > 1 ? 's' : ''}
              {r.not_evaluable > 0 && ` · ${r.not_evaluable} non évaluable${r.not_evaluable > 1 ? 's' : ''}`}
            </p>
          </div>
        ) : (
          <p className="body">Aucune séance évaluée.</p>
        )}
        {r.respected !== null && r.respected !== undefined && r.evaluated > 0 && (
          <ul className="metric-tiles">
            <Tile label="Respectées">{r.respected}</Tile>
            <Tile label="Non respectées">{r.evaluated - r.respected}</Tile>
          </ul>
        )}
      </section>
      {(ctlUp !== null || r.records.length > 0) && (
        <section className="section" aria-labelledby="review-form">
          <h2 id="review-form" className="section-label">
            Forme et records
          </h2>
          {ctlUp !== null && (
            <div>
              <p className="metric-xl">
                {Math.round(r.ctl_start!)} <span aria-label="à">→</span> {Math.round(r.ctl_end!)}
                <small>CTL · indicatif</small>
              </p>
              <p className="body-sm">
                {ctlUp >= 0 ? `+${ctlUp}` : ctlUp} en {weeks} semaine{weeks > 1 ? 's' : ''}
              </p>
            </div>
          )}
          {r.records.length > 0 && (
            <ul className="metric-tiles">
              {r.records.map((e) => (
                <Tile key={e.distance_m} label={distanceName(e.distance_m)}>
                  <Spoken said={raceTime(e.time_s)} />{' '}
                  <small>
                    {e.previous_s ? (
                      <>
                        contre <Spoken said={raceTime(e.previous_s)} />
                      </>
                    ) : (
                      'nouveau record'
                    )}
                  </small>
                </Tile>
              ))}
            </ul>
          )}
        </section>
      )}
      <section className="section" aria-labelledby="review-feelings">
        <h2 id="review-feelings" className="section-label">
          Ressentis
        </h2>
        <ul className="card feelings-card">
          {FEELINGS.map(([k, icon, word]) => (
            <li key={k}>
              <span aria-hidden="true">{icon}</span>
              <strong>{r.feelings[k] ?? 0}</strong>
              <span>{word}</span>
            </li>
          ))}
        </ul>
      </section>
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
  )
}
