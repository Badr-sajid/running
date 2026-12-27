import { useRef, useState } from 'react'
import { saveFirstName, type Me } from '../me'
import PrimaryButton from '../ui/PrimaryButton'
import TextField from '../ui/TextField'

type Props = {
  initial: string
  action: string
  onSaved: (me: Me) => void
}

// The first-name field and its button, shared by Bienvenue and Profil › Prénom.
export default function FirstNameForm({ initial, action, onSaved }: Props) {
  const [value, setValue] = useState(initial)
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const field = useRef<HTMLInputElement>(null)
  const empty = value.trim() === ''

  async function submit() {
    if (empty || busy) return
    setBusy(true)
    setError(undefined)
    try {
      onSaved(await saveFirstName(value))
    } catch (failure) {
      setError((failure as Error).message)
      field.current?.focus()
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <TextField
        ref={field}
        label="Ton prénom"
        value={value}
        onChange={setValue}
        onSubmit={() => void submit()}
        error={error}
        maxLength={40}
        autoComplete="given-name"
      />
      <PrimaryButton
        onPress={() => void submit()}
        busy={busy}
        disabledReason={empty ? 'Écris ton prénom pour continuer.' : undefined}
        onDisabledPress={() => field.current?.focus()}
      >
        {busy ? 'Enregistrement…' : action}
      </PrimaryButton>
    </>
  )
}
