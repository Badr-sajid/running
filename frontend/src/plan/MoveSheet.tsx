import { useState } from 'react'
import { moveWorkout, readMoveOptions, type DayOptionOut, type WorkoutOut } from '../data/plans'
import { ApiError } from '../data/http'
import { offlineReason, useConnection } from '../data/connection'
import { useResource } from '../data/useResource'
import { dayMonth, weekdayDayMonth } from '../format'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'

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
  const disabledReason = !chosen ? 'Choisis un jour.' : blocking ? `Plafond de sécurité : ${blocking}` : offlineReason(reach)
  return (
    <section className="section" aria-labelledby="move-title">
      <h2 id="move-title" className="section-label">
        Déplacer « {workout.name} »
      </h2>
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
            <span className="body">Semaine du {dayMonth(o.week)}</span>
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
          <ul className="list" aria-label="Jours possibles">
            {o.days.map((d) => (
              <li key={d.day}>
                <button
                  type="button"
                  className={`list-row day-option${chosen?.day === d.day ? ' day-option--chosen' : ''}`}
                  aria-pressed={chosen?.day === d.day}
                  disabled={d.state !== 'possible'}
                  onClick={() => setChosen(d)}
                >
                  <span className="list-row__label">{weekdayDayMonth(d.day)}</span>
                  <span className="list-row__sub">
                    {d.state === 'current' ? 'Jour actuel' : d.reason}
                    {d.judged.blocking.length > 0 && '⛔ plafond de sécurité'}
                    {d.judged.blocking.length === 0 && d.judged.warnings.length > 0 && '⚠️ volume de la semaine'}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      {chosen &&
        [...chosen.judged.warnings, ...chosen.judged.infos].map((note) => (
          <p key={note} className="meta" role="note">
            {note}
          </p>
        ))}
      {refusal && (
        <p role="alert" className="banner banner--warning">
          {refusal}
        </p>
      )}
      <PrimaryButton onPress={save} busy={busy} disabledReason={disabledReason}>
        Enregistrer
      </PrimaryButton>
      <SecondaryButton onPress={onClose}>Fermer</SecondaryButton>
    </section>
  )
}
