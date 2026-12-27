import type { Said } from '../format'

// Shows the text and gives VoiceOver its spoken form (EXPERIENCE.md, « Lecture vocale »).
export default function Spoken({ said, className }: { said: Said; className?: string }) {
  if (said.text === said.spoken) return <span className={className}>{said.text}</span>
  return (
    <span className={className}>
      <span aria-hidden="true">{said.text}</span>
      <span className="visually-hidden">{said.spoken}</span>
    </span>
  )
}
