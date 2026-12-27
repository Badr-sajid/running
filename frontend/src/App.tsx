import ConnectionProvider from './data/ConnectionProvider'
import SyncProvider from './data/SyncProvider'
import { readMe, type Me } from './data/api'
import { useResource } from './data/useResource'
import Onboarding from './screens/Onboarding'
import Welcome from './screens/Welcome'
import Shell from './shell/Shell'
import PrimaryButton from './ui/PrimaryButton'

export default function App() {
  return (
    <ConnectionProvider>
      <Opening />
    </ConnectionProvider>
  )
}

// The backend says where the first opening goes on (welcome, import, done).
function Opening() {
  const me = useResource('me', readMe)
  const { data, replace } = me

  if (!data) {
    if (!me.failed) return <main className="screen" aria-busy="true" />
    return (
      <main className="screen">
        <p role="alert" className="banner banner--warning">
          Serveur injoignable — vérifie Tailscale.
        </p>
        <PrimaryButton onPress={me.reload}>Réessayer</PrimaryButton>
      </main>
    )
  }
  const update = (next: Me) => replace(next)
  switch (data.onboarding) {
    case 'welcome':
      return <Welcome onDone={update} />
    case 'import':
      return <Onboarding onDone={() => replace({ ...data, onboarding: 'done' })} />
    case 'done':
      return (
        <SyncProvider>
          <Shell me={data} onMeChange={update} />
        </SyncProvider>
      )
  }
}
