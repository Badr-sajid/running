import { useState } from 'react'
import { cancelWorkout, readWorkout, type StepOut } from '../data/plans'
import { ApiError } from '../data/http'
import { offlineReason, useConnection } from '../data/connection'
import { useSync } from '../data/sync'
import { useResource } from '../data/useResource'
import { approxPace, fullDay, km, minutes, pace, type Said } from '../format'
import Impediment from '../plan/Impediment'
import { BLOCK_NAMES } from '../plan/names'
import { StatGroup, StateBadge } from '../plan/SeanceParts'
import RunResult from '../run/RunResult'
import BackLink from '../ui/BackLink'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'
import SecondaryButton from '../ui/SecondaryButton'
import Spoken from '../ui/Spoken'

type Props = { workoutId: string; onBack: () => void; backLabel: string }

function amount(step: StepOut) {
  if (step.distance_m === null) return step.duration_s !== null ? <Spoken said={minutes(step.duration_s)} /> : null
  return step.distance_m < 1000 ? `${step.distance_m} m` : km(step.distance_m)
}

const range = (low: number, high: number): Said =>
  low === high ? pace(low) : { text: `${pace(low).text.replace(' /km', '')}–${pace(high).text}`, spoken: `de ${pace(low).spoken} à ${pace(high).spoken}` }

// A Bloc row (bloc-row): name and amount on the left, target on the right.
function Step({ step }: { step: StepOut }) {
  return (
    <li className="bloc-row">
      <span className="bloc-row__name">
        {BLOCK_NAMES[step.kind] ?? step.kind}
        <small>{amount(step)}</small>
      </span>
      <span className="bloc-row__target">
        {step.pace ? (
          <strong>
            <Spoken said={range(step.pace.low_s_per_km, step.pace.high_s_per_km)} />
          </strong>
        ) : (
          <>
            <strong>
              {step.hr_high_bpm !== null
                ? `${step.hr_low_bpm ? `${step.hr_low_bpm}–` : '< '}${step.hr_high_bpm} bpm`
                : step.hr_first_zone === step.hr_last_zone
                  ? `Zone ${step.hr_last_zone}`
                  : `Zones ${step.hr_first_zone} à ${step.hr_last_zone}`}
            </strong>
            {step.approx_pace && (
              <small>
                <Spoken said={approxPace(step.approx_pace.display_s_per_km)} />
              </small>
            )}
          </>
        )}
      </span>
    </li>
  )
}

// A Séance (FR-21, UX-DR31): purpose, sensations, figures, Blocs. Once réalisée, its
// run comes first, with the verdicts, after the Ressenti only (stories 4.4 to 4.6).
export default function WorkoutDetail({ workoutId, onBack, backLabel }: Props) {
  const workout = useResource(`workout:${workoutId}`, () => readWorkout(workoutId))
  const { refresh, running } = useSync()
  const { reach } = useConnection()
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [refusal, setRefusal] = useState<string | null>(null)
  const w = workout.data
  if (!w) return <BackLink to={backLabel} onBack={onBack} />

  const cancel = () => {
    setBusy(true)
    setRefusal(null)
    cancelWorkout(w.id).then(
      (next) => {
        workout.replace(next)
        setConfirming(false)
        setBusy(false)
      },
      (error: unknown) => {
        setBusy(false)
        setConfirming(false)
        if (error instanceof ApiError && error.code === 'WORKOUT_NOT_CANCELLABLE') {
          setRefusal(error.detail ?? 'Cette Séance ne peut plus être annulée.')
          workout.reload() // a run came: the screen shows it
        } else setRefusal(error instanceof ApiError && error.network ? 'Pas de réseau : rien n’a été annulé.' : 'L’annulation a échoué. Réessaie.')
      },
    )
  }
  const waiting = w.is_today && !w.run_id && w.status === 'planned'
  return (
    <>
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>{w.name}</ScreenTitle>
        <p className="meta">{w.is_today ? `Aujourd’hui · ${fullDayShort(w.day)}` : capitalized(fullDay(w.day))}</p>
        <div className="chips-row">
          {w.kind === 'race' && <span className="badge">Épreuve</span>}
          {!w.run_id && <StateBadge status={w.status} isToday={w.is_today} />}
        </div>
      </div>
      {w.cap_warning && (
        <p className="banner banner--warning" role="note">
          <span aria-hidden="true">⚠️ </span>
          {w.cap_warning}
        </p>
      )}
      {w.run_id && <RunResult runId={w.run_id} purpose={w.purpose} sensations={w.sensations} />}
      {!w.run_id && (
        <section className="section" aria-label="But de la séance">
          <StatGroup workout={w} />
          <p className="body">{w.purpose}</p>
          {w.sensations && (
            <p className="expected-feel">
              <b>Sensations</b> — {lowerFirst(w.sensations)}
            </p>
          )}
        </section>
      )}
      {!w.run_id && (
      <section className="section" aria-labelledby="blocks">
        <h2 id="blocks" className="section-label">
          Blocs
        </h2>
        <ol className="bloc-card">
          {w.blocks.map((b, i) =>
            b.repeat ? (
              <li key={i} className="bloc-repeat">
                <span className="bloc-repeat__count">{b.repeat} ×</span>
                <ol>
                  {b.steps.map((s, j) => (
                    <Step key={j} step={s} />
                  ))}
                </ol>
              </li>
            ) : (
              <Step key={i} step={b.steps[0]} />
            ),
          )}
        </ol>
      </section>
      )}
      {w.cancel_reason && <p className="meta">{w.cancel_reason}</p>}
      {refusal && (
        <p role="alert" className="banner banner--warning">
          {refusal}
        </p>
      )}
      {waiting && (
        <section className="section" aria-label="En attente de la course">
          <p className="body-sm">Pas encore de course. Ouvre HealthFit pour l’envoyer, puis rafraîchis.</p>
          <button
            type="button"
            className="button-text button-text--start"
            aria-disabled={running || offlineReason(reach) ? 'true' : undefined}
            onClick={() => !running && !offlineReason(reach) && refresh()}
          >
            {running ? 'Synchro…' : 'Rafraîchir'}
          </button>
        </section>
      )}
      {/* The shortcut, on today's Séance only, until it is réalisée (UX-DR25). */}
      {w.can_cancel && w.is_today && <Impediment onChanged={workout.reload} />}
      {w.can_cancel &&
        !w.is_today &&
        (confirming ? (
          <div className="action-bar">
            <p className="body">Annuler « {w.name} » ? Elle sera retirée de ta montre, et le Plan ne bouge pas.</p>
            <PrimaryButton onPress={cancel} busy={busy} disabledReason={offlineReason(reach)}>
              Annuler la séance
            </PrimaryButton>
            <SecondaryButton onPress={() => setConfirming(false)}>Garder la séance</SecondaryButton>
          </div>
        ) : (
          <SecondaryButton onPress={() => setConfirming(true)}>Annuler la séance</SecondaryButton>
        ))}
    </>
  )
}

const capitalized = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
const lowerFirst = (text: string) => text.charAt(0).toLowerCase() + text.slice(1)
const fullDayShort = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'short' })
