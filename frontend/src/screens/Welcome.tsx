import type { Me } from '../me'
import ScreenTitle from '../ui/ScreenTitle'
import FirstNameForm from './FirstNameForm'

// First opening: only the first name, no tab bar (FR2, UX-DR10).
export default function Welcome({ onDone }: { onDone: (me: Me) => void }) {
  return (
    <main className="screen">
      <div className="screen-header">
        <ScreenTitle className="greeting">Bienvenue</ScreenTitle>
        <p className="body">Comment tu t'appelles ?</p>
      </div>
      <FirstNameForm initial="" action="Continuer" onSaved={onDone} />
    </main>
  )
}
