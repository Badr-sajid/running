import { useState } from 'react'
import { moveWorkout, readMoveOptions, type DayOptionOut, type WorkoutOut } from '../data/plans'
import { ApiError } from '../data/http'
import { offlineReason, useConnection } from '../data/connection'
import { useResource } from '../data/useResource'
import { dayMonth, fullDay, weekdayDayMonth } from '../format'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'
import Sheet from '../ui/Sheet'

const shortWeekday = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString('fr-FR', { weekday: 'short' })

type Props = { workout: WorkoutOut; onMoved: (next: WorkoutOut, notes: string[]) => void; onClose: () => void }

// « Déplacer » (story 6.1, UX-DR23, UX-DR24): the server gives the days and judges
// each one. A safety cap crossed disables « Enregistrer » and names the gap; a
// weekly volume crossed or a day off the habits is said, without blocking.
export default function MoveSheet({ workout, onMoved, onClose }: Props) {
  const [week, setWeek] = useState<string | undefined>(undefined)
  const options = useResource(`move:${workout.id}:${week ?? ''}`, () => readMoveOptions(workout.id, week))
  const { reach } = useConnection()
  const [chosen, setChosen] = useState<DayOptionOut | null>(null)
  const [busy, setBusy] = useState(false)
  const [refusal, setRefusal] = useState<string | null>(null)
  const o = options.data

  const save = () => {
    if (!chosen) return
    setBusy(true)
    setRefusal(null)
    moveWorkout(workout.id, chosen.day).then(
      (moved) => {
        setBusy(false)
        onMoved(moved.workout, [...moved.judged.warnings, ...moved.judged.infos])
      },
      (error: unknown) => {
        setBusy(false)
        setRefusal(
          error instanceof ApiError && error.detail
            ? error.detail
            : error instanceof ApiError && error.network
              ? 'Pas de réseau : rien n’a été déplacé.'
              : 'Le déplacement a échoué. Réessaie.',
        )
        options.reload()
      },
    )
  }
  const blocking = chosen?.judged.blocking[0]
  const disabledReason = !chosen ? 'Choisis un jour.' : blocking ? 'Choisis un autre jour pour enregistrer.' : offlineReason(reach)
  return (
    <Sheet title="Déplacer une séance" onClose={onClose}>
      <p className="field">
        <span className="field__label">Quelle séance ?</span>
        <span className="field__input field__input--static">
          {workout.name} · {weekdayDayMonth(workout.day)}
        </span>
      </p>
      {o && (
        <>
          <div className="week-nav">
            <button
              type="button"
              className="icon-button"
              aria-label="Semaine précédente"
              disabled={!o.previous_week}
              onClick={() => o.previous_week && (setWeek(o.previous_week), setChosen(null))}
            >
              ‹
            </button>
            <span className="field__label">Nouveau jour · semaine du {dayMonth(o.week)}</span>
            <button
              type="button"
              className="icon-button"
              aria-label="Semaine suivante"
              disabled={!o.next_week}
              onClick={() => o.next_week && (setWeek(o.next_week), setChosen(null))}
            >
              ›
            </button>
          </div>
          <div className="day-chips" role="radiogroup" aria-label="Nouveau jour">
            {o.days.map((d) => {
              const chosenHere = chosen?.day === d.day
              const why = d.state === 'current' ? 'jour actuel' : d.reason
              return (
                <button
                  key={d.day}
                  type="button"
                  role="radio"
                  aria-checked={chosenHere}
                  aria-disabled={d.state !== 'possible' ? 'true' : undefined}
                  aria-label={`${fullDay(d.day)}${d.state !== 'possible' && why ? `, ${why}` : ''}`}
                  className={`day-chip${chosenHere ? ' day-chip--on' : ''}${d.state === 'current' ? ' day-chip--current' : ''}`}
                  onClick={() => d.state === 'possible' && setChosen(d)}
                >
                  <span>{shortWeekday(d.day)}</span>
                  <span>{Number(d.day.slice(8, 10))}</span>
                </button>
              )
            })}
          </div>
          <p className="sheet__subtitle">Grisé : jour déjà occupé ou passé.</p>
        </>
      )}
      {chosen &&
        chosen.judged.warnings.map((note) => (
          <p key={note} className="banner banner--warning" role="status">
            <span aria-hidden="true">⚠️ </span>
            {note}
          </p>
        ))}
      {chosen &&
        chosen.judged.infos.map((note) => (
          <p key={note} className="sheet__subtitle" role="status">
            {note}
          </p>
        ))}
      {blocking && (
        <p role="alert" className="banner banner--warning">
          <b>⚠️ {blocking}</b>
        </p>
      )}
      {refusal && (
        <p role="alert" className="banner banner--warning">
          {refusal}
        </p>
      )}
      <PrimaryButton onPress={save} busy={busy} disabledReason={disabledReason}>
        Enregistrer
      </PrimaryButton>
      <SecondaryButton onPress={onClose}>Annuler</SecondaryButton>
    </Sheet>
  )
}
