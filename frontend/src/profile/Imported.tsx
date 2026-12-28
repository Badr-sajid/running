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

type Fatigue = ProfileOut['fatigue']
type EpisodeOut = Fatigue['episodes'][number]

const SIGNAL_WORDS = { resting_hr: 'FC au repos', sleep: 'sommeil' } as const

// « Suivi du surmenage » (EXPERIENCE.md § Component Patterns): one line, the last
// episode seen, the Ligne de base being built, or « Rien à signaler »; never a diagnosis.
function fatigueLine(fatigue: Fatigue): Said {
  const last: EpisodeOut | undefined = fatigue.episodes[0]
  if (last) {
    const signals = last.measured.map((m) => `${SIGNAL_WORDS[m.name]} ${m.name === 'sleep' ? 'sous' : 'au-dessus de'} ta normale`)
    const after = fatigue.observation_only ? ' Observé seulement, ton plan ne change pas.' : ''
    const day = dayMonth(last.triggered_on)
    return {
      text: `Signes de fatigue le ${day} : 🥵 ×3${signals.map((x) => ` et ${x}`).join('')}.${after}`,
      spoken: `Signes de fatigue le ${day} : dur, 3 fois${signals.map((x) => ` et ${x}`).join('')}.${after}`,
    }
  }
  const building = fatigue.signals.filter((x) => !x.ready && x.days > 0)
  if (!fatigue.signals.some((x) => x.ready)) {
    const most = Math.max(0, ...building.map((x) => x.days))
    const needed = fatigue.signals[0]?.needed ?? 28
    const text = `Ligne de base en construction : ${most} jours sur ${needed}. Pas encore utilisée.`
    return { text, spoken: text }
  }
  return { text: 'Rien à signaler', spoken: 'Rien à signaler' }
}

// Sleep may never come from intervals.icu (AR10): said once, under the line.
const sleepMissing = (fatigue: Fatigue) => fatigue.signals.some((x) => x.name === 'sleep' && x.days === 0)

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
          Suivi du surmenage
        </h2>
        <ul className="list">
          <li className="list-row list-row--static">
            <Spoken said={fatigueLine(profile.fatigue)} className="list-row__label" />
          </li>
        </ul>
        {sleepMissing(profile.fatigue) && <p className="meta">Durée de sommeil non reçue : signal ignoré.</p>}
      </section>
    </>
  )
}
