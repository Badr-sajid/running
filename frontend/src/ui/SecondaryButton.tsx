import { useId, type ReactNode } from 'react'

type Props = { children: ReactNode; onPress: () => void; disabledReason?: string; busy?: boolean }

// Same rules as PrimaryButton: a disabled button says why just above it (UX-DR7).
export default function SecondaryButton({ children, onPress, disabledReason, busy }: Props) {
  const reasonId = useId()
  const disabled = disabledReason !== undefined
  return (
    <div className="button-block">
      {disabled && (
        <p id={reasonId} className="disabled-reason">
          {disabledReason}
        </p>
      )}
      <button
        type="button"
        className="button button--secondary"
        aria-disabled={disabled || busy ? 'true' : undefined}
        aria-describedby={disabled ? reasonId : undefined}
        onClick={() => {
          if (!disabled && !busy) onPress()
        }}
      >
        {children}
      </button>
    </div>
  )
}
