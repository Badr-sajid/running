import { useEffect, useState } from 'react'
import {
  editWorkout,
  previewEdit,
  readEditOptions,
  type EditIn,
  type EditPreviewOut,
  type StepOut,
  type WorkoutOut,
} from '../data/plans'
import { ApiError } from '../data/http'
import { offlineReason, useConnection } from '../data/connection'
import { useResource } from '../data/useResource'
import { km, pace, weekdayDayMonth } from '../format'
import { KIND_NAMES, REF_NAMES } from './names'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'
import Sheet from '../ui/Sheet'

type Props = {
  workout: WorkoutOut
  onEdited: (next: WorkoutOut, notes: string[]) => void
  onClose: () => void
  // the same change, asked to the AI: it restructures the Séance (Badr, 2026-12-31)
  onAskAi?: (sentence: string) => void
}

function target(step: StepOut): string {
  if (step.pace) return pace(step.pace.display_s_per_km).text
  const zones = step.hr_first_zone === step.hr_last_zone ? `zone ${step.hr_last_zone}` : `zones ${step.hr_first_zone} à ${step.hr_last_zone}`
  return step.hr_high_bpm !== null ? `${zones} (${step.hr_low_bpm || '…'}–${step.hr_high_bpm} bpm)` : zones
}

// The change as one sentence for « Demander à l'IA », which then structures it.
function sentence(workout: WorkoutOut, draft: EditIn): string {
  const amount = draft.volume_unit === 'm' ? `${draft.volume_amount / 1000} km` : `${Math.round(draft.volume_amount / 60)} min`
  return (
    `Séance du ${weekdayDayMonth(workout.day)} (${workout.name}) : je veux : ${KIND_NAMES[draft.kind]} ` +
    `en ${REF_NAMES[draft.ref] ?? draft.ref}, ${amount} de travail. Structure-la toi-même.`
  )
}

// « Modifier à la main » (story 6.2, FR22): the type, the volume, and an intensity
// from a named list with the target it gives. Judged live by the server: a rise
// over a safety cap is refused with its gap; a lower distance never is.
export default function EditSheet({ workout, onEdited, onClose, onAskAi }: Props) {
  const options = useResource(`edit:${workout.id}`, () => readEditOptions(workout.id))
  const { reach } = useConnection()
  const [draft, setDraft] = useState<EditIn | null>(null)
  const [preview, setPreview] = useState<EditPreviewOut | null>(null)
  const [busy, setBusy] = useState(false)
  const [refusal, setRefusal] = useState<string | null>(null)
  const o = options.data
  const current: EditIn | null =
    draft ?? (o ? { kind: o.kind, ref: o.ref, volume_amount: o.volume_amount, volume_unit: o.volume_unit } : null)

  useEffect(() => {
    if (!draft) return
    let live = true
    previewEdit(workout.id, draft).then(
      (next) => live && (setPreview(next), setRefusal(null)),
      (error: unknown) => live && (setPreview(null), setRefusal(error instanceof ApiError && error.detail ? error.detail : null)),
    )
    return () => {
      live = false
    }
  }, [draft, workout.id])

  if (!o || !current) return null
  const refs = o.kinds.find((k) => k.kind === current.kind)?.refs ?? []
  const change = (next: Partial<EditIn>) => setDraft({ ...current, ...next })
  const amount = current.volume_unit === 'm' ? current.volume_amount / 1000 : current.volume_amount / 60

  const save = () => {
    if (!draft) return
    setBusy(true)
    editWorkout(workout.id, draft).then(
      (edited) => {
        setBusy(false)
        onEdited(edited.workout, [...edited.judged.warnings, ...edited.judged.infos])
      },
      (error: unknown) => {
        setBusy(false)
        setRefusal(
          error instanceof ApiError && error.detail
            ? error.detail
            : error instanceof ApiError && error.network
              ? 'Pas de réseau : rien n’a été modifié.'
              : 'La modification a échoué. Réessaie.',
        )
      },
    )
  }
  const blocking = preview?.judged.blocking[0]
  const disabledReason = !draft
    ? 'Change le type, le volume ou l’intensité.'
    : blocking
      ? `Plafond de sécurité : ${blocking}`
      : !preview
        ? (refusal ?? 'Vérification…')
        : offlineReason(reach)
  return (
    <Sheet title="Modifier à la main" onClose={onClose}>
      <p className="field">
        <span className="field__label">Quelle séance ?</span>
        <span className="field__input field__input--static">
          {workout.name} · {weekdayDayMonth(workout.day)}
        </span>
      </p>
      <label className="field">
        <span className="field__label">Type</span>
        <select
          className="field__input"
          value={current.kind}
          onChange={(e) => {
            const kind = e.target.value as EditIn['kind']
            const first = o.kinds.find((k) => k.kind === kind)?.refs[0]?.ref ?? current.ref
            change({ kind, ref: first })
          }}
        >
          {o.kinds.map((k) => (
            <option key={k.kind} value={k.kind}>
              {KIND_NAMES[k.kind]}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        <span className="field__label">Intensité</span>
        <select className="field__input" value={current.ref} onChange={(e) => change({ ref: e.target.value })}>
          {refs.map((r) => (
            <option key={r.ref} value={r.ref}>
              {REF_NAMES[r.ref] ?? r.ref} · {target(r.target)}
            </option>
          ))}
        </select>
      </label>
      <div className="edit-volume">
        <label className="field">
          <span className="field__label">{current.volume_unit === 'm' ? 'Distance (km)' : 'Durée (min)'}</span>
          <input
            className="field__input"
            type="number"
            inputMode="decimal"
            min={current.volume_unit === 'm' ? 0.5 : 5}
            step={current.volume_unit === 'm' ? 0.5 : 5}
            value={amount}
            onChange={(e) => {
              const typed = Number(e.target.value)
              if (!(typed > 0)) return
              change({ volume_amount: Math.round(current.volume_unit === 'm' ? typed * 1000 : typed * 60) })
            }}
          />
        </label>
        <SecondaryButton
          onPress={() =>
            change(
              current.volume_unit === 'm'
                ? { volume_unit: 's', volume_amount: Math.max(300, Math.round(workout.duration_s / 300) * 300) }
                : { volume_unit: 'm', volume_amount: Math.max(1000, Math.round(workout.distance_m / 500) * 500) },
            )
          }
        >
          {current.volume_unit === 'm' ? 'En minutes' : 'En kilomètres'}
        </SecondaryButton>
      </div>
      {preview && (
        <p className="body" aria-live="polite">
          {preview.name} · {km(preview.distance_m)}
        </p>
      )}
      {preview &&
        [...preview.judged.warnings, ...preview.judged.infos].map((note) => (
          <p key={note} className="banner banner--warning" role="status">
            <span aria-hidden="true">⚠️ </span>
            {note}
          </p>
        ))}
      {refusal && (
        <p role="alert" className="banner banner--warning">
          <span aria-hidden="true">⚠️ </span>
          {refusal}
        </p>
      )}
      {blocking && (
        <p role="alert" className="banner banner--warning">
          <b>⚠️ {blocking}</b>
        </p>
      )}
      {draft && (
        <p className="meta">
          {draft.kind === o.kind
            ? 'Sans l’IA, la structure de la séance reste : seules les répétitions ou la durée du travail changent.'
            : 'Sans l’IA, la séance prend une structure simple. Avec l’IA, elle est structurée pour son rôle.'}
        </p>
      )}
      <PrimaryButton onPress={save} busy={busy} disabledReason={blocking ? 'Choisis une autre valeur pour enregistrer.' : disabledReason}>
        Enregistrer sans l’IA
      </PrimaryButton>
      {draft && onAskAi && (
        <SecondaryButton onPress={() => onAskAi(sentence(workout, draft))}>Faire avec l’IA</SecondaryButton>
      )}
      <SecondaryButton onPress={onClose}>Annuler</SecondaryButton>
    </Sheet>
  )
}
