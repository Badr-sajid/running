import { useId, useState } from 'react'
import { readWorkout, type PlanOut, type WorkoutOut } from '../data/plans'
import { weekdayDayMonth } from '../format'
import AiEditSheet from './AiEditSheet'
import EditSheet from './EditSheet'
import MoveSheet from './MoveSheet'
import SecondaryButton from '../ui/SecondaryButton'
import Sheet from '../ui/Sheet'

type Mode = 'move' | 'edit'
type Props = {
  plan: PlanOut
  onClose: () => void
  // after a change: the Plan is read again, and what was said shows on the screen
  onChanged: (notes: string[]) => void
}

// Sheet « Modifier le plan » (UX-DR23): three modes, then « Quelle séance ? » for
// Déplacer and Modifier à la main: only the Séances to come, never the Épreuve.
export default function ModifySheet({ plan, onClose, onChanged }: Props) {
  const [mode, setMode] = useState<Mode | 'ai' | null>(null)
  const [workout, setWorkout] = useState<WorkoutOut | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [asked, setAsked] = useState('')
  // A past day is never « planned » any more (story 4.9): the server has the last word.
  const choices = plan.weeks.flatMap((w) => w.workouts).filter((w) => w.status === 'planned' && w.kind !== 'race')

  const pick = (id: string) => {
    setError(null)
    readWorkout(id).then(
      (found) => (found.can_edit ? setWorkout(found) : setError('Cette séance ne peut plus être modifiée.')),
      () => setError('Rien n’a pu être lu. Réessaie.'),
    )
  }

  if (mode === 'ai')
    return (
      <AiEditSheet
        initial={asked}
        onClose={(message) => {
          onChanged(message ? [message] : [])
          onClose()
        }}
      />
    )
  if (mode === 'move' && workout)
    return (
      <MoveSheet
        workout={workout}
        onMoved={(_, said) => onChanged(['Séance déplacée. Elle part sur ta montre.', ...said])}
        onClose={onClose}
      />
    )
  if (mode === 'edit' && workout)
    return (
      <EditSheet
        workout={workout}
        onEdited={(_, said) => onChanged(['Séance modifiée. Elle part sur ta montre.', ...said])}
        onAskAi={(text) => {
          setAsked(text)
          setMode('ai')
        }}
        onClose={onClose}
      />
    )
  if (mode)
    return (
      <Sheet title="Quelle séance ?" onClose={onClose} onBack={() => setMode(null)}>
        {choices.length === 0 ? (
          <p className="body">Aucune séance à venir ne peut être changée.</p>
        ) : (
          <ul className="list">
            {choices.map((w) => (
              <li key={w.id}>
                <button type="button" className="choice-row" onClick={() => pick(w.id)}>
                  <span className="choice-row__text">
                    <span>{w.name}</span>
                    <span className="choice-row__sub">{weekdayDayMonth(w.day)}</span>
                  </span>
                  <span className="choice-row__chevron" aria-hidden="true">
                    ›
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {error && (
          <p className="banner banner--warning" role="alert">
            {error}
          </p>
        )}
        <SecondaryButton onPress={onClose}>Annuler</SecondaryButton>
      </Sheet>
    )
  return (
    <Sheet title="Modifier le plan" subtitle="Chaque changement est revérifié, puis republié sur ta montre." onClose={onClose}>
      <ul className="list">
        <Choice label="Déplacer" sub="Changer le jour d’une séance" onPress={() => setMode('move')} />
        <Choice label="Modifier à la main" sub="Distance, allure, type" onPress={() => setMode('edit')} />
        <Choice label="Demander à l’IA" sub="En une phrase, je te propose, tu confirmes" onPress={() => setMode('ai')} />
      </ul>
      <SecondaryButton onPress={onClose}>Annuler</SecondaryButton>
    </Sheet>
  )
}

function Choice({ label, sub, onPress }: { label: string; sub: string; onPress: () => void }) {
  const subId = useId()
  return (
    <li>
      <button type="button" className="choice-row" aria-label={label}
        aria-describedby={subId} onClick={onPress}>
        <span className="choice-row__text">
          <span>{label}</span>
          <span id={subId} className="choice-row__sub">
            {sub}
          </span>
        </span>
        <span className="choice-row__chevron" aria-hidden="true">
          ›
        </span>
      </button>
    </li>
  )
}
