type Props = {
  label: string
  value?: string
  // The value as VoiceOver reads it, when it differs from the text (« 4:25 /km »).
  spokenValue?: string
  onPress: () => void
}

// A list row that opens a screen: label, optional value, chevron (DESIGN.md list-row).
export default function ListRow({ label, value, spokenValue, onPress }: Props) {
  return (
    <li>
      <button
        type="button"
        className="list-row"
        aria-label={value ? `${label}, ${spokenValue ?? value}` : label}
        onClick={onPress}
      >
        <span className="list-row__label">{label}</span>
        {value && <span className="list-row__value">{value}</span>}
        <span className="list-row__chevron" aria-hidden="true">
          ›
        </span>
      </button>
    </li>
  )
}
