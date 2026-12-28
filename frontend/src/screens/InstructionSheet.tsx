import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../data/http'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'
import TextArea from '../ui/TextArea'

type Props = {
  onClose: () => void
  onRegenerate: (instruction: string) => Promise<void>
  onAbandon: () => Promise<void>
}

// The Consigne sheet (FR-6, UX-DR20): a modal dialog, so the background is inert; the
// focus goes to its title, and back to « Refuser » when it closes (UX-DR8, UX-DR48).
export default function InstructionSheet({ onClose, onRegenerate, onAbandon }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const node = dialog.current
    // showModal makes the background inert; without it (old engines), just open.
    if (node && !node.open) {
      if (typeof node.showModal === 'function') node.showModal()
      else node.setAttribute('open', '')
    }
    title.current?.focus()
    return () => node?.close?.()
  }, [])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (e) {
      setError(e instanceof ApiError && e.detail ? e.detail : 'Rien n’a été enregistré : réessaie.')
      setBusy(false)
    }
  }

  return (
    <dialog ref={dialog} className="sheet" aria-labelledby="sheet-title" onCancel={onClose}>
      <h2 id="sheet-title" ref={title} tabIndex={-1} className="title-md">
        Ce qui ne va pas
      </h2>
      <TextArea
        label="Ta consigne"
        help="Par exemple « moins de volume en semaine 3 »."
        value={text}
        maxLength={500}
        onChange={setText}
      />
      {error && <p className="field__error">{error}</p>}
      <PrimaryButton
        onPress={() => run(() => onRegenerate(text.trim()))}
        busy={busy}
        disabledReason={text.trim() ? undefined : 'Écris ta consigne pour régénérer.'}
      >
        Régénérer
      </PrimaryButton>
      <SecondaryButton onPress={() => run(onAbandon)} busy={busy}>
        Abandonner ce plan
      </SecondaryButton>
      <SecondaryButton onPress={onClose}>Fermer</SecondaryButton>
    </dialog>
  )
}
