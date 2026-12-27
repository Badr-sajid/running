import { useNavigation } from '../shell/navigation'
import ListRow from '../ui/ListRow'
import ScreenTitle from '../ui/ScreenTitle'

// The Plan tab is a hub; Plan actuel and Historique come with their epics (story 2.7).
export default function PlanHub() {
  const { push } = useNavigation()
  return (
    <>
      <ScreenTitle>Plan</ScreenTitle>
      <ul className="list">
        <ListRow label="Profil coureur" onPress={() => push('plan/runner-profile')} />
      </ul>
    </>
  )
}
