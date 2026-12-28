import { useId } from 'react'

type Props = {
  label: string
  value: string
  onChange: (value: string) => void
  help?: string
  maxLength?: number
  disabled?: boolean
  onBlur?: () => void
}

export default function TextArea({ label, value, onChange, help, maxLength, disabled, onBlur }: Props) {
  const id = useId()
  const helpId = useId()
  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      <textarea
        id={id}
        className="field__input field__input--area"
        value={value}
        maxLength={maxLength}
        disabled={disabled}
        aria-describedby={help ? helpId : undefined}
        onChange={(event) => onChange(event.target.value)}
        onBlur={onBlur}
      />
      {help && (
        <p id={helpId} className="field__help">
          {help}
        </p>
      )}
    </div>
  )
}
