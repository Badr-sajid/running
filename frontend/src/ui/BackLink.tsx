export default function BackLink({ to, onBack }: { to: string; onBack: () => void }) {
  return (
    <button type="button" className="back-link" onClick={onBack}>
      ‹ {to}
    </button>
  )
}
