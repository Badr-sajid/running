import type { Me } from '../me'
import { useSync } from '../data/sync'
import PlanCard from '../plan/PlanCard'
import { usePlanState } from '../plan/usePlanState'
import ScreenTitle from '../ui/ScreenTitle'
import SyncIndicator from '../ui/SyncIndicator'
import { usePullToRefresh } from '../usePullToRefresh'

// Accueil: what to run today, in one card (FR-20, story 3.13).
export default function Home({ me }: { me: Me }) {
  const { refresh } = useSync()
  const state = usePlanState()
  usePullToRefresh(() => {
    refresh()
    state.reload()
  })
  return (
    <>
      <SyncIndicator />
      <ScreenTitle className="greeting">{`Salut ${me.first_name}`}</ScreenTitle>
      {state.data && <PlanCard state={state.data} onChange={state.reload} />}
    </>
  )
}
