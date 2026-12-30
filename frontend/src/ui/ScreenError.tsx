import { Component, type ReactNode } from 'react'
import ScreenTitle from './ScreenTitle'
import SecondaryButton from './SecondaryButton'

type Props = { children: ReactNode; onBack: () => void }
type State = { error: Error | null }

// A screen that throws never leaves a blank page: the error is said, with a way
// back, and its message helps to find the cause.
export default class ScreenError extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error) {
    console.error(error)
  }

  render() {
    const { error } = this.state
    if (!error) return this.props.children
    return (
      <section className="section" role="alert">
        <ScreenTitle>Cet écran n’a pas pu s’afficher</ScreenTitle>
        <p className="body">Ton plan et tes données ne sont pas touchés. Reviens en arrière, puis réessaie.</p>
        <p className="meta">Détail : {error.message || String(error)}</p>
        <SecondaryButton onPress={this.props.onBack}>Revenir</SecondaryButton>
      </section>
    )
  }
}
