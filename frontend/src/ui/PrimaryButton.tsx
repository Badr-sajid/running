import { useId, type ReactNode } from 'react'

type Props = {
  children: ReactNode
  onPress: () => void
  // When set, the button is disabled: the reason shows just above it, the button
  // stays reachable by VoiceOver, and a tap calls onDisabledPress (UX-DR7).
  disabledReason?: string
  onDisabledPress?: () => void
  busy?: boolean
}

export default function PrimaryButton({ children, onPress, disabledReason, onDisabledPress, busy }: Props) {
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
        className="button button--primary"
        aria-disabled={disabled || busy ? 'true' : undefined}
        aria-describedby={disabled ? reasonId : undefined}
        onClick={() => {
          if (busy) return
          if (disabled) onDisabledPress?.()
          else onPress()
        }}
      >
        {children}
      </button>
    </div>
  )
}
