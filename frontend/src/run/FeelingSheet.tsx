import { useEffect, useRef, useState } from 'react'
import { sendFeeling, type FeelingValue, type PendingFeelingOut } from '../data/feelings'
import { when } from '../format'
import SecondaryButton from '../ui/SecondaryButton'

const OPTIONS: { value: FeelingValue; emoji: string; label: string }[] = [
  { value: 'easy', emoji: '😌', label: 'facile' },
  { value: 'normal', emoji: '😐', label: 'normal' },
  { value: 'hard', emoji: '🥵', label: 'dur' },
]
// A tap this soon after the opening is a tap meant for the screen below (UX-DR32).
export const GUARD_MS = 500

type Props = {
  run: PendingFeelingOut
  onSent: () => void
  onLater: () => void
}

// The Ressenti sheet (FR12, UX-DR32): one tap, no figure, no way to close it without an
// answer, except « Plus tard » once a send has failed.
export default function FeelingSheet({ run, onSent, onLater }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const openedAt = useRef(0)
  const [sending, setSending] = useState<FeelingValue | null>(null)
  const [failed, setFailed] = useState<FeelingValue | null>(null)

  useEffect(() => {
    const node = dialog.current
    // showModal makes the background inert; without it (old engines), just open.
    if (node && !node.open) {
      if (typeof node.showModal === 'function') node.showModal()
      else node.setAttribute('open', '')
    }
    openedAt.current = Date.now()
    title.current?.focus()
    return () => node?.close?.()
  }, [])

  async function choose(value: FeelingValue, retry = false) {
    if (sending) return
    if (!retry && Date.now() - openedAt.current < GUARD_MS) return
    setSending(value)
    setFailed(null)
    try {
      await sendFeeling(run.icu_activity_id, value)
      onSent()
    } catch {
      setFailed(value)
      setSending(null)
    }
  }

  const day = new Date(run.started_at)
  return (
    <dialog
      ref={dialog}
      className="sheet"
      aria-labelledby="feeling-title"
      aria-describedby="feeling-rule"
      // Escape and the back gesture do not close it: an answer is needed.
      onCancel={(event) => event.preventDefault()}
    >
      <h2 id="feeling-title" ref={title} tabIndex={-1} className="title-md">
        Comment tu l’as sentie ?
      </h2>
      <p className="body">Ta course est arrivée. Ton ressenti d’abord, les chiffres ensuite.</p>
      <p className="caption">
        {run.workout_name ?? 'Course libre'}, {when(day)}
      </p>
      <p id="feeling-rule" className="caption">
        Un seul choix, il ne pourra plus être modifié.
      </p>
      {failed ? (
        <>
          <p className="field__error" role="alert">
            Ton ressenti n’a pas pu être envoyé.
          </p>
          <SecondaryButton onPress={() => void choose(failed, true)}>Réessayer</SecondaryButton>
          <SecondaryButton onPress={onLater}>Plus tard</SecondaryButton>
        </>
      ) : (
        <div className="feeling-options" role="group" aria-labelledby="feeling-title">
          {OPTIONS.map((o) => (
            <button
              key={o.value}
              type="button"
              className="feeling-option"
              aria-busy={sending === o.value}
              disabled={sending !== null}
              onClick={() => void choose(o.value)}
            >
              <span aria-hidden="true" className="feeling-option__emoji">
                {o.emoji}
              </span>
              {o.label}
            </button>
          ))}
        </div>
      )}
    </dialog>
  )
}
