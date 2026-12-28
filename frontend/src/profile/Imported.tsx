import type { ProfileOut } from '../data/api'
import {
  bpm,
  distanceName,
  hoursMinutes,
  monthYear,
  dayMonth,
  dayMonthYear,
  plain,
  raceTime,
  trendLine,
  type Said,
} from '../format'
import Spoken from '../ui/Spoken'

export const ZONES_TOO_FEW =
  'Tes zones FC d’intervals.icu ne conviennent pas : il m’en faut au moins cinq. Corrige-les dans intervals.icu, puis rafraîchis.'

type SignalOut = ProfileOut['fatigue']['signals'][number]

const SIGNAL_LABEL = { resting_hr: 'FC au repos', sleep: 'Durée de sommeil' } as const

// Story 8.1 (UX-DR12): the Ligne de base fills up first; a signal without it is
// ignored, and sleep may never come from intervals.icu (AR10).
function signalLine(signal: SignalOut): Said | string {
  if (signal.name === 'sleep' && signal.days === 0) return 'Non reçue : signal ignoré'
  if (!signal.ready || signal.mean === null || signal.recent === null)
    return `${signal.days} jours sur ${signal.needed}`
  const show = signal.name === 'sleep' ? hoursMinutes : bpm
  const usual = show(signal.mean)
  const recent = show(signal.recent)
  return {
    text: `${recent.text} sur 7 jours · habituel ${usual.text}`,
    spoken: `${recent.spoken} sur 7 jours, habituel ${usual.spoken}`,
  }
}

type EpisodeOut = ProfileOut['fatigue']['episodes'][number]

// Story 8.2 (AR45): what the detector saw, with the measured gap; never a diagnosis.
function episodeLine(episode: EpisodeOut): Said {
  const measured = episode.measured.map((m) => {
    const show = m.name === 'sleep' ? hoursMinutes : bpm
    const recent = show(m.recent)
    const usual = show(m.mean)
    return {
      text: `${SIGNAL_LABEL[m.name]} ${recent.text} sur 7 jours, habituel ${usual.text}`,
      spoken: `${SIGNAL_LABEL[m.name]} ${recent.spoken} sur 7 jours, habituel ${usual.spoken}`,
    }
  })
  return {
    text: ['3 Courses 🥵 d’affilée', ...measured.map((m) => m.text)].join(' · '),
    spoken: ['3 Courses dures d’affilée', ...measured.map((m) => m.spoken)].join(', '),
  }
}

const episodeLabel = (episode: EpisodeOut) =>
  episode.ended_on === null
    ? `Fatigue observée depuis le ${dayMonth(episode.triggered_on)}`
    : `Fatigue observée du ${dayMonth(episode.triggered_on)} au ${dayMonth(episode.ended_on)}`

function Row({ label, value, sub }: { label: string; value: Said | string; sub?: string }) {
  const said = typeof value === 'string' ? { text: value, spoken: value } : value
  return (
    <li className="list-row list-row--static">
      <span className="list-row__label">
        {label}
        {sub && <span className="list-row__sub">{sub}</span>}
      </span>
      <Spoken said={said} className="list-row__value" />
    </li>
  )
}

// Imported values, read-only: they come from intervals.icu (FR-2, UX-DR11, UX-DR12).
export default function Imported({ profile }: { profile: ProfileOut }) {
  const { records, trend_days: days } = profile
  const gapNote = records.basis === 'real' ? 'En allure brute : pas d’allure ajustée à la pente.' : undefined
  return (
    <>
      <section className="section" aria-labelledby="records">
        <h2 id="records" className="section-label">
          Records
        </h2>
        {records.efforts.length === 0 ? (
          <p className="body">Pas encore de record : ils arrivent avec tes courses.</p>
        ) : (
          <ul className="list">
            {records.efforts.map((effort) => {
              const time = raceTime(effort.time_s)
              const when = monthYear(effort.day)
              return (
                <Row
                  key={effort.distance_m}
                  label={distanceName(effort.distance_m)}
                  value={{ text: `${time.text} · ${when}`, spoken: `${time.spoken}, ${when}` }}
                />
              )
            })}
          </ul>
        )}
        {records.covers_since && (
          <p className="meta">Sur tes courses depuis le {dayMonthYear(records.covers_since)}.</p>
        )}
        {gapNote && <p className="meta">{gapNote}</p>}
      </section>

      <section className="section" aria-labelledby="form">
        <h2 id="form" className="section-label">
          Forme
        </h2>
        <ul className="list">
          <Row label="FC au repos" value={trendLine(profile.resting_hr.latest, profile.resting_hr.before, days, bpm)} />
          <Row
            label="Durée de sommeil"
            value={trendLine(profile.sleep_s.latest, profile.sleep_s.before, days, hoursMinutes)}
          />
          <Row label="CTL" sub="indicatif" value={trendLine(profile.ctl.latest, profile.ctl.before, days, plain)} />
          <Row
            label="Zones FC"
            value={
              profile.hr_zones.bounds.length
                ? { text: `${profile.hr_zones.bounds.join(' · ')} bpm`, spoken: `${profile.hr_zones.bounds.join(', ')} battements par minute` }
                : 'Pas de zones'
            }
          />
        </ul>
        {profile.hr_zones.too_few && (
          <p role="status" className="banner banner--warning">
            {ZONES_TOO_FEW}
          </p>
        )}
      </section>

      <section className="section" aria-labelledby="fatigue">
        <h2 id="fatigue" className="section-label">
          Suivi de la fatigue
        </h2>
        <ul className="list">
          {profile.fatigue.signals.map((signal) => (
            <Row
              key={signal.name}
              label={SIGNAL_LABEL[signal.name]}
              sub={signal.ready ? undefined : 'pas encore utilisé'}
              value={signalLine(signal)}
            />
          ))}
        </ul>
        {profile.fatigue.episodes.length > 0 && (
          <ul className="list" aria-label="Fatigues observées">
            {profile.fatigue.episodes.map((episode) => (
              <li key={episode.triggered_on} className="list-row list-row--static">
                <span className="list-row__label">
                  {episodeLabel(episode)}
                  <Spoken said={episodeLine(episode)} className="list-row__sub" />
                </span>
              </li>
            ))}
          </ul>
        )}
        {profile.fatigue.observation_only && (
          <p className="meta">Observation seule : je note ce que je vois, sans toucher ton Plan.</p>
        )}
      </section>
    </>
  )
}
