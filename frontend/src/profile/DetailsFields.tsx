import { DayChoice, DayToggles } from '../ui/DayChips'
import TextArea from '../ui/TextArea'
import TextField from '../ui/TextField'
import type { Draft, Period } from './draft'

type Props = { draft: Draft; onChange: (draft: Draft) => void; disabled?: boolean }

const INJURIES_HELP =
  'Pris en compte pour construire ton plan. Une douleur aujourd’hui ? Passe par Empêchement › Blessé.'

// What the import does not know: injuries, available days, long run, unavailability
// (FR-2, FR-3). Shared by the onboarding form and Plan › Profil coureur › Modifier.
export default function DetailsFields({ draft, onChange, disabled }: Props) {
  const set = (changes: Partial<Draft>) => onChange({ ...draft, ...changes })
  const setPeriod = (index: number, changes: Partial<Period>) =>
    set({ periods: draft.periods.map((p, i) => (i === index ? { ...p, ...changes } : p)) })

  return (
    <>
      <section className="section" aria-labelledby="injuries">
        <h2 id="injuries" className="section-label">
          Blessures
        </h2>
        <TextArea
          label="Blessures actuelles"
          value={draft.injuriesCurrent}
          onChange={(injuriesCurrent) => set({ injuriesCurrent })}
          maxLength={2000}
          disabled={disabled}
        />
        <TextArea
          label="Blessures passées"
          value={draft.injuriesPast}
          onChange={(injuriesPast) => set({ injuriesPast })}
          help={INJURIES_HELP}
          maxLength={2000}
          disabled={disabled}
        />
      </section>

      <section className="section" aria-labelledby="availability">
        <h2 id="availability" className="section-label">
          Disponibilités
        </h2>
        <DayToggles
          label="Jours disponibles"
          selected={draft.days}
          disabled={disabled}
          // A day made unavailable cannot stay the long run day: choose again.
          onChange={(days) => set({ days, longRun: draft.longRun && days.includes(draft.longRun) ? draft.longRun : null })}
        />
        <DayChoice
          label="Jour de la sortie longue"
          help="Parmi tes jours disponibles."
          selected={draft.longRun}
          allowed={draft.days}
          disabled={disabled}
          onChange={(longRun) => set({ longRun })}
        />
      </section>

      <section className="section" aria-labelledby="unavailability">
        <h2 id="unavailability" className="section-label">
          Périodes d&apos;indisponibilité
        </h2>
        {draft.periods.length === 0 && <p className="body">Aucune pour l&apos;instant.</p>}
        {draft.periods.map((period, index) => (
          <div key={index} className="period" role="group" aria-label={`Période ${index + 1}`}>
            <TextField
              label="Du"
              type="date"
              value={period.start}
              onChange={(start) => setPeriod(index, { start })}
              disabled={disabled}
            />
            <TextField
              label="Au"
              type="date"
              value={period.end}
              onChange={(end) => setPeriod(index, { end })}
              error={period.start && period.end && period.end < period.start ? 'la fin est avant le début.' : undefined}
              disabled={disabled}
            />
            <TextField
              label="Raison (facultatif)"
              value={period.note}
              onChange={(note) => setPeriod(index, { note })}
              maxLength={200}
              disabled={disabled}
            />
            <button
              type="button"
              className="link-button"
              disabled={disabled}
              onClick={() => set({ periods: draft.periods.filter((_, i) => i !== index) })}
            >
              Retirer cette période
            </button>
          </div>
        ))}
        <button
          type="button"
          className="link-button"
          disabled={disabled}
          onClick={() => set({ periods: [...draft.periods, { start: '', end: '', note: '' }] })}
        >
          Ajouter une période
        </button>
      </section>
    </>
  )
}
