import { forwardRef, useId } from 'react'

type Props = {
  label: string
  value: string
  onChange: (value: string) => void
  onSubmit?: () => void
  onBlur?: () => void
  help?: string
  // Shown in place of the help; read by VoiceOver starting with « Erreur ».
  error?: string
  maxLength?: number
  autoComplete?: string
  placeholder?: string
  inputMode?: 'text' | 'decimal' | 'numeric'
  type?: 'text' | 'date'
  disabled?: boolean
}

const TextField = forwardRef<HTMLInputElement, Props>(function TextField(
  { label, value, onChange, onSubmit, onBlur, help, error, maxLength, autoComplete, placeholder, inputMode, type, disabled },
  ref,
) {
  const inputId = useId()
  const noteId = useId()
  const note = error ?? help
  return (
    <div className="field">
      <label className="field__label" htmlFor={inputId}>
        {label}
      </label>
      <input
        ref={ref}
        id={inputId}
        className="field__input"
        value={value}
        maxLength={maxLength}
        autoComplete={autoComplete}
        placeholder={placeholder}
        inputMode={inputMode}
        type={type}
        disabled={disabled}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={note ? noteId : undefined}
        onChange={(event) => onChange(event.target.value)}
        onBlur={onBlur}
        onKeyDown={(event) => {
          if (event.key === 'Enter') onSubmit?.()
        }}
      />
      {note && (
        <p id={noteId} className={error ? 'field__error' : 'field__help'}>
          {error ? `Erreur : ${error}` : help}
        </p>
      )}
    </div>
  )
})

export default TextField
