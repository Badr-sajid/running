import { useState } from 'react'
import { cancelWorkout, readWorkout, type StepOut } from '../data/plans'
import { ApiError } from '../data/http'
import { offlineReason, useConnection } from '../data/connection'
import { useSync } from '../data/sync'
import { useResource } from '../data/useResource'
import { approxPace, fullDay, km, minutes, pace } from '../format'
import EditSheet from '../plan/EditSheet'
import Impediment from '../plan/Impediment'
import MoveSheet from '../plan/MoveSheet'
import { BLOCK_NAMES, KIND_NAMES, STATUS_NAMES } from '../plan/names'
import RunResult from '../run/RunResult'
import BackLink from '../ui/BackLink'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'
import SecondaryButton from '../ui/SecondaryButton'
import Spoken from '../ui/Spoken'

type Props = { workoutId: string; onBack: () => void; backLabel: string }

function amount(step: StepOut) {
  if (step.distance_m === null) return null
  return step.distance_m < 1000 ? `${step.distance_m} m` : km(step.distance_m)
}

function Step({ step }: { step: StepOut }) {
  const length = amount(step)
  return (
    <li className="block-step">
      <span className="list-row__label">{BLOCK_NAMES[step.kind] ?? step.kind}</span>
      <span className="list-row__sub">
        {length ?? (step.duration_s !== null && <Spoken said={minutes(step.duration_s)} />)}
        {' · '}
        {step.pace ? (
          <Spoken said={pace(step.pace.display_s_per_km)} />
        ) : (
          <>
            {step.hr_first_zone === step.hr_last_zone
              ? `Zone ${step.hr_last_zone}`
              : `Zones ${step.hr_first_zone} à ${step.hr_last_zone}`}
            {step.hr_high_bpm !== null && ` (${step.hr_low_bpm || '…'}–${step.hr_high_bpm} bpm)`}
            {step.approx_pace && (
              <>
                {' · '}
                <Spoken said={approxPace(step.approx_pace.display_s_per_km)} />
              </>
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
  const [editing, setEditing] = useState<'menu' | 'move' | 'edit' | null>(null)
  const [notes, setNotes] = useState<string[]>([])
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
  return (
    <>
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>{w.name}</ScreenTitle>
      </div>
      {w.kind === 'race' && <p className="race-badge">🏁 Épreuve</p>}
      <p className="meta">
        {KIND_NAMES[w.kind]} · {fullDay(w.day)}
        {STATUS_NAMES[w.status] && <span className="tag"> · {STATUS_NAMES[w.status]}</span>}
      </p>
      {w.cap_warning && (
        <p className="cap-warning" role="note">
          <span aria-hidden="true">⚠️ </span>
          Plus longue que ton plafond : {w.cap_warning}
        </p>
      )}
      {w.run_id && <RunResult runId={w.run_id} />}
      <section className="section" aria-labelledby="purpose">
        <h2 id="purpose" className="section-label">
          But
        </h2>
        <p className="body">{w.purpose}</p>
        <h2 className="section-label">Sensations attendues</h2>
        <p className="body">{w.sensations}</p>
        <p className="body">
          {km(w.distance_m)} · <Spoken said={minutes(w.duration_s)} />
        </p>
      </section>
      <section className="section" aria-labelledby="blocks">
        <h2 id="blocks" className="section-label">
          Blocs
        </h2>
        <ol className="list">
          {w.blocks.map((b, i) =>
            b.repeat ? (
              <li key={i} className="block-repeat">
                <span className="list-row__label">{b.repeat} fois</span>
                <ol className="list list--nested">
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
      {w.cancel_reason && <p className="meta">{w.cancel_reason}</p>}
      {refusal && (
        <p role="alert" className="banner banner--warning">
          {refusal}
        </p>
      )}
      {notes.map((note) => (
        <p key={note} className="meta" role="note">
          {note}
        </p>
      ))}
      {w.can_edit && editing === 'move' && (
        <MoveSheet
          workout={w}
          onMoved={(next, said) => {
            workout.replace(next)
            setNotes(['Séance déplacée. Elle part sur ta montre.', ...said])
            setEditing(null)
          }}
          onClose={() => setEditing(null)}
        />
      )}
      {w.can_edit && editing === 'edit' && (
        <EditSheet
          workout={w}
          onEdited={(next, said) => {
            workout.replace(next)
            setNotes(['Séance modifiée. Elle part sur ta montre.', ...said])
            setEditing(null)
          }}
          onClose={() => setEditing(null)}
        />
      )}
      {w.can_edit && editing === 'menu' && (
        <div className="action-bar">
          <SecondaryButton onPress={() => (setEditing('move'), setNotes([]))}>Déplacer</SecondaryButton>
          <SecondaryButton onPress={() => (setEditing('edit'), setNotes([]))}>Modifier à la main</SecondaryButton>
          <SecondaryButton onPress={() => setEditing(null)}>Fermer</SecondaryButton>
        </div>
      )}
      {w.can_edit && editing === null && <SecondaryButton onPress={() => setEditing('menu')}>Modifier</SecondaryButton>}
      {/* Today's Séance: « Dernière minute » replaces the simple cancel (story 6.3). */}
      {w.can_cancel && w.is_today && <Impediment onChanged={workout.reload} />}
      {w.can_cancel &&
        !w.is_today &&
        (confirming ? (
          <div className="action-bar">
            <p className="body">
              Annuler « {w.name} » ? Elle sera retirée de ta montre, et le Plan ne bouge pas.
            </p>
            <PrimaryButton onPress={cancel} busy={busy} disabledReason={offlineReason(reach)}>
              Annuler la séance
            </PrimaryButton>
            <SecondaryButton onPress={() => setConfirming(false)}>Garder la séance</SecondaryButton>
          </div>
        ) : (
          <SecondaryButton onPress={() => setConfirming(true)}>Annuler la séance</SecondaryButton>
        ))}
      {w.is_today && !w.run_id && (
        <section className="section">
          <p className="meta">Ouvre HealthFit après ta course pour qu’elle remonte.</p>
          <SecondaryButton onPress={refresh} busy={running} disabledReason={offlineReason(reach)}>
            {running ? 'Synchro…' : 'Rafraîchir'}
          </SecondaryButton>
        </section>
      )}
    </>
  )
}
