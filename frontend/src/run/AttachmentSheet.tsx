import { useEffect, useRef, useState } from 'react'
import { answerAttachment, type PendingAttachmentOut } from '../data/feelings'
import { fullDay } from '../format'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'
import { GUARD_MS } from './FeelingSheet'

type Props = {
  question: PendingAttachmentOut
  onAnswered: () => void
  onLater: () => void
}

const weekday = (iso: string) => fullDay(iso).split(' ')[0]

// « C'est ta séance de … ? » (FR11, UX-DR33): asked before the Ressenti, never closed
// without an answer, no figure of the run.
export default function AttachmentSheet({ question, onAnswered, onLater }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const openedAt = useRef(0)
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState<boolean | null>(null)

  useEffect(() => {
    const node = dialog.current
    if (node && !node.open) {
      if (typeof node.showModal === 'function') node.showModal()
      else node.setAttribute('open', '')
    }
    openedAt.current = Date.now()
    title.current?.focus()
    return () => node?.close?.()
  }, [])

  async function answer(yes: boolean, retry = false) {
    if (busy) return
    if (!retry && Date.now() - openedAt.current < GUARD_MS) return
    setBusy(true)
    setFailed(null)
    try {
      await answerAttachment(question.icu_activity_id, yes)
      onAnswered()
    } catch {
      setFailed(yes)
      setBusy(false)
    }
  }

  const short = question.reason === 'short'
  return (
    <dialog
      ref={dialog}
      className="sheet"
      aria-labelledby="attachment-title"
      onCancel={(event) => event.preventDefault()}
    >
      <h2 id="attachment-title" ref={title} tabIndex={-1} className="title-md">
        {short ? 'C’est ta séance du jour ?' : `C’est ta séance de ${weekday(question.workout_day)} ?`}
      </h2>
      <p className="body">{question.workout_name}</p>
      {short && <p className="caption">Ta course est bien plus courte que prévu.</p>}
      {failed !== null ? (
        <>
          <p className="field__error" role="alert">
            Ta réponse n’a pas pu être envoyée.
          </p>
          <SecondaryButton onPress={() => void answer(failed, true)}>Réessayer</SecondaryButton>
          <SecondaryButton onPress={onLater}>Plus tard</SecondaryButton>
        </>
      ) : (
        <>
          <PrimaryButton onPress={() => void answer(true)} busy={busy}>
            Oui, c’est elle
          </PrimaryButton>
          <SecondaryButton onPress={() => void answer(false)}>Non, course libre</SecondaryButton>
        </>
      )}
    </dialog>
  )
}
