import { useId } from 'react'
import { DAYS, DAY_NAMES, dayName, type Day } from '../days'

type Common = { label: string; help?: string; disabled?: boolean }

// Toggle chips, several choices: available days (UX-DR15). Each says its state with
// « ✓ », never with colour alone; VoiceOver hears a checkbox.
export function DayToggles({
  label,
  help,
  selected,
  onChange,
  disabled,
}: Common & { selected: Day[]; onChange: (days: Day[]) => void }) {
  const labelId = useId()
  const helpId = useId()
  return (
    <div className="field">
      <p id={labelId} className="field__label">
        {label}
      </p>
      <div className="chips" role="group" aria-labelledby={labelId} aria-describedby={help ? helpId : undefined}>
        {DAYS.map((day) => {
          const on = selected.includes(day)
          return (
            <button
              key={day}
              type="button"
              role="checkbox"
              aria-checked={on}
              aria-label={dayName(day)}
              aria-disabled={disabled ? 'true' : undefined}
              className="chip"
              onClick={() => {
                if (disabled) return
                onChange(on ? selected.filter((d) => d !== day) : DAYS.filter((d) => d === day || selected.includes(d)))
              }}
            >
              {on && <span aria-hidden="true" className="chip__check">✓</span>}
              <span aria-hidden="true">{DAY_NAMES[day][0]}</span>
            </button>
          )
        })}
      </div>
      {help && (
        <p id={helpId} className="field__help">
          {help}
        </p>
      )}
    </div>
  )
}

// Choice chips, one choice: the long run day. Only available days can be chosen,
// the others are greyed; VoiceOver hears a radio group (UX-DR15).
export function DayChoice({
  label,
  help,
  selected,
  allowed,
  onChange,
  disabled,
}: Common & { selected: Day | null; allowed: Day[]; onChange: (day: Day) => void }) {
  const labelId = useId()
  const helpId = useId()
  return (
    <div className="field">
      <p id={labelId} className="field__label">
        {label}
      </p>
      <div className="chips" role="radiogroup" aria-labelledby={labelId} aria-describedby={help ? helpId : undefined}>
        {DAYS.map((day) => {
          const on = selected === day
          const possible = allowed.includes(day)
          return (
            <button
              key={day}
              type="button"
              role="radio"
              aria-checked={on}
              aria-label={dayName(day)}
              aria-disabled={!possible || disabled ? 'true' : undefined}
              className="chip"
              onClick={() => {
                if (possible && !disabled) onChange(day)
              }}
            >
              {on && <span aria-hidden="true" className="chip__check">✓</span>}
              <span aria-hidden="true">{DAY_NAMES[day][0]}</span>
            </button>
          )
        })}
      </div>
      {help && (
        <p id={helpId} className="field__help">
          {help}
        </p>
      )}
    </div>
  )
}
