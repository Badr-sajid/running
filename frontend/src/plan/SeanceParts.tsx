import type { WorkoutSummary } from '../data/plans'
import { km, minutes, pace } from '../format'
import Spoken from '../ui/Spoken'
import { KIND_NAMES } from './names'

// The pieces of a Séance card (DESIGN.md § Séance): type chip, state badge, the
// three figures and the « pourquoi » line.

export function TypeChip({ kind }: { kind: WorkoutSummary['kind'] }) {
  return (
    <span className="chip-type">
      <span aria-hidden="true">●</span>
      {KIND_NAMES[kind]}
    </span>
  )
}

// The state in a word, never by colour alone; nothing for a Séance à venir.
function stateBadge(status: string, isToday: boolean): { text: string; tone?: 'ok' | 'ko' } | null {
  switch (status) {
    case 'done':
      return { text: '✓ réalisée', tone: 'ok' }
    case 'missed':
      return { text: 'manquée' }
    case 'cancelled':
      return { text: 'annulée' }
    default:
      return isToday ? { text: 'en attente de la course' } : null
  }
}

export function StateBadge({ status, isToday }: { status: string; isToday: boolean }) {
  const badge = stateBadge(status, isToday)
  if (!badge) return null
  return <span className={`badge${badge.tone ? ` badge--${badge.tone}` : ''}`}>{badge.text}</span>
}

// distance · durée · allure ou FC cible (stat-group)
export function StatGroup({ workout }: { workout: WorkoutSummary }) {
  const target = workout.target_pace
    ? { value: pace(workout.target_pace.display_s_per_km), label: 'allure cible' }
    : workout.target_hr_high
      ? {
          value: {
            text: `${workout.target_hr_low ? `${workout.target_hr_low}–` : '< '}${workout.target_hr_high}`,
            spoken: workout.target_hr_low
              ? `de ${workout.target_hr_low} à ${workout.target_hr_high} battements par minute`
              : `moins de ${workout.target_hr_high} battements par minute`,
          },
          label: 'bpm, FC cible',
        }
      : null
  return (
    <dl className="stat-group">
      <div>
        <dt>distance</dt>
        <dd>{km(workout.distance_m)}</dd>
      </div>
      <div>
        <dt>durée</dt>
        <dd>
          <Spoken said={minutes(workout.duration_s)} />
        </dd>
      </div>
      {target && (
        <div>
          <dt>{target.label}</dt>
          <dd>
            <Spoken said={{ text: target.value.text.replace(' /km', ''), spoken: target.value.spoken }} />
          </dd>
        </div>
      )}
    </dl>
  )
}

export function WhyLine({ why }: { why: string | null | undefined }) {
  if (!why) return null
  return (
    <p className="why-line">
      <b>Pourquoi cette séance</b> — {why}
    </p>
  )
}
