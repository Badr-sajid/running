import { useState } from 'react'
import { offlineReason, useConnection } from '../data/connection'
import { readNote, writeNote } from '../data/feelings'
import { useResource } from '../data/useResource'
import SecondaryButton from '../ui/SecondaryButton'
import TextArea from '../ui/TextArea'

export const MAX_NOTE = 2000

// « Mes notes » (story 4.19, UX-DR38): saved when the field is left. A failed save
// keeps the text on screen, with « Réessayer ». Never sent to the AI.
export default function RunNote({ runId }: { runId: string }) {
  const note = useResource(`note:${runId}`, () => readNote(runId))
  const { reach } = useConnection()
  const [draft, setDraft] = useState<string | null>(null)
  const [state, setState] = useState<'idle' | 'saving' | 'saved' | 'failed'>('idle')
  const reason = offlineReason(reach)
  const text = draft ?? note.data?.text ?? ''

  const save = () => {
    if (draft === null || draft === (note.data?.text ?? '')) return
    setState('saving')
    writeNote(runId, draft).then(
      (kept) => {
        note.replace(kept)
        setDraft(null)
        setState('saved')
      },
      () => setState('failed'),
    )
  }

  return (
    <section className="section" aria-labelledby="notes">
      <h2 id="notes" className="section-label">
        Mes notes
      </h2>
      <TextArea
        label="Ce que les chiffres ne disent pas"
        value={text}
        onChange={(value) => {
          setDraft(value)
          setState('idle')
        }}
        onBlur={save}
        maxLength={MAX_NOTE}
        disabled={reason !== undefined}
        help={reason ?? 'Pour toi seul : jamais envoyé à l’IA.'}
      />
      {state === 'saved' && <p className="meta">Note enregistrée.</p>}
      {state === 'failed' && (
        <>
          <p role="alert" className="banner banner--warning">
            Note non enregistrée. Ton texte est toujours là.
          </p>
          <SecondaryButton onPress={save} disabledReason={reason}>
            Réessayer
          </SecondaryButton>
        </>
      )}
    </section>
  )
}
