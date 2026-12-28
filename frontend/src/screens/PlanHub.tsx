import PlanCard from '../plan/PlanCard'
import { usePlanState } from '../plan/usePlanState'
import { useNavigation } from '../shell/navigation'
import ListRow from '../ui/ListRow'
import ScreenTitle from '../ui/ScreenTitle'

// The Plan tab is a hub (story 2.7): the card of the current state, Plan actuel, the
// Historique of the closed Plans (story 5.5), the Profil coureur.
export default function PlanHub() {
  const { push } = useNavigation()
  const state = usePlanState()
  const active = state.data?.active
  return (
    <>
      <ScreenTitle>Plan</ScreenTitle>
      {state.data && <PlanCard state={state.data} onChange={state.reload} reviewLabel="Bilan de ton plan" />}
      <ul className="list">
        {active && <ListRow label="Plan actuel" onPress={() => push(`plan-view:${active.plan_id}`)} />}
        <ListRow label="Historique" onPress={() => push('plan/history')} />
        <ListRow label="Profil coureur" onPress={() => push('plan/runner-profile')} />
      </ul>
    </>
  )
}
