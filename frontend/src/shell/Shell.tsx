import { useState, type ReactElement } from 'react'
import type { Me } from '../me'
import { useSync } from '../data/sync'
import Generating from '../screens/Generating'
import Home from '../screens/Home'
import History from '../plan/History'
import ReviewScreen from '../plan/ReviewScreen'
import NewGoal from '../screens/NewGoal'
import PaceThreshold from '../screens/PaceThreshold'
import PlanHub from '../screens/PlanHub'
import PlanView from '../screens/PlanView'
import WorkoutDetail from '../screens/WorkoutDetail'
import Profile, { EditFirstName } from '../screens/Profile'
import ProfileDetailsEdit from '../screens/ProfileDetailsEdit'
import RunnerProfile from '../screens/RunnerProfile'
import Sync from '../screens/Sync'
import FeelingQueue from '../run/FeelingQueue'
import RunScreen from '../run/RunScreen'
import ConnectionBanner from '../ui/ConnectionBanner'
import { NavigationContext, TABS, type TabId } from './navigation'
import ScreenError from '../ui/ScreenError'
import TabBar from './TabBar'

type Props = { me: Me; onMeChange: (me: Me) => void }

// Each tab keeps its own stack, two levels at most under its root (UX-DR5).
const ROOTS: Record<TabId, string> = { home: 'home', plan: 'plan', sync: 'sync', profile: 'profile' }

export default function Shell({ me, onMeChange }: Props) {
  const sync = useSync()
  const [tab, setTab] = useState<TabId>('home')
  const [stacks, setStacks] = useState<Record<TabId, string[]>>({
    home: ['home'],
    plan: ['plan'],
    sync: ['sync'],
    profile: ['profile'],
  })

  function select(next: TabId) {
    // A new tap on the active tab goes back to the top of its stack.
    if (next === tab) setStacks((all) => ({ ...all, [tab]: [ROOTS[tab]] }))
    setTab(next)
    window.scrollTo({ top: 0 })
  }

  const navigation = {
    push: (screen: string) => {
      setStacks((all) => ({ ...all, [tab]: [...all[tab], screen].slice(0, 3) }))
      window.scrollTo({ top: 0 })
    },
    back: () => setStacks((all) => ({ ...all, [tab]: all[tab].slice(0, -1) })),
    // In place of the screen shown: the generation gives way to its Plan.
    replace: (screen: string) => {
      setStacks((all) => ({ ...all, [tab]: [...all[tab].slice(0, -1), screen] }))
      window.scrollTo({ top: 0 })
    },
  }

  const back = () => navigation.back()
  const label = TABS.find((t) => t.id === tab)!.label
  const screens: Record<string, (arg?: string) => ReactElement> = {
    home: () => <Home me={me} />,
    plan: () => <PlanHub />,
    // Reached from the Accueil and from the Plan hub alike (UX-DR30).
    goal: () => <NewGoal onBack={back} backLabel={label} />,
    generating: (id) => <Generating planId={id!} onBack={back} backLabel={label} />,
    'plan-view': (id) => <PlanView planId={id!} onBack={back} backLabel={label} />,
    workout: (id) => <WorkoutDetail workoutId={id!} onBack={back} backLabel={label} />,
    run: (id) => <RunScreen runId={id!} onBack={back} backLabel={label} />,
    review: (id) => <ReviewScreen planId={id!} onBack={back} backLabel={label} />,
    'plan/history': () => <History onBack={back} backLabel={label} />,
    'plan/runner-profile': () => <RunnerProfile onBack={back} />,
    'plan/threshold': () => <PaceThreshold onBack={back} />,
    'plan/profile-details': () => <ProfileDetailsEdit onBack={back} />,
    sync: () => <Sync />,
    profile: () => <Profile me={me} />,
    'profile/first-name': () => (
      <EditFirstName
        me={me}
        onBack={back}
        onSaved={(saved) => {
          onMeChange(saved)
          back()
        }}
      />
    ),
  }
  const stack = stacks[tab]
  // A screen id may carry one argument: « plan/workout:<id> ».
  const [name, arg] = stack[stack.length - 1].split(':')

  return (
    <NavigationContext.Provider value={navigation}>
      <main className="screen screen--tabbed" key={`${tab}/${stack.join('/')}`}>
        <ConnectionBanner />
        <ScreenError onBack={stack.length > 1 ? back : () => select('home')}>
          {(screens[name] ?? screens[ROOTS[tab]])(arg)}
        </ScreenError>
      </main>
      <FeelingQueue />
      <TabBar
        active={tab}
        onSelect={select}
        alerts={sync.status.data?.reception_ok === false ? { sync: 'erreur de synchro' } : {}}
      />
    </NavigationContext.Provider>
  )
}
