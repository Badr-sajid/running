import type { Me } from '../me'
import { readRuns } from '../data/feelings'
import { useSync } from '../data/sync'
import { useResource } from '../data/useResource'
import { weekdayDayMonth } from '../format'
import { useNavigation } from '../shell/navigation'
import PlanCard from '../plan/PlanCard'
import { usePlanState } from '../plan/usePlanState'
import ScreenTitle from '../ui/ScreenTitle'
import SyncIndicator from '../ui/SyncIndicator'
import { usePullToRefresh } from '../usePullToRefresh'

// Accueil: what to run today, in one card (FR-20, story 3.13).
export default function Home({ me }: { me: Me }) {
  const { refresh } = useSync()
  const state = usePlanState()
  const runs = useResource('runs', readRuns)
  const { push } = useNavigation()
  usePullToRefresh(() => {
    refresh()
    state.reload()
    runs.reload()
  })
  const last = runs.data?.last_feedback
  return (
    <>
      <SyncIndicator />
      <ScreenTitle className="greeting">{`Salut ${me.first_name}`}</ScreenTitle>
      {state.data && <PlanCard state={state.data} onChange={state.reload} />}
      {last && (
        <section className="section" aria-labelledby="last-feedback">
          <h2 id="last-feedback" className="section-label">
            Dernier feedback
          </h2>
          <button type="button" className="list-row" onClick={() => push(`run:${last.icu_activity_id}`)}>
            <span className="list-row__label">
              {last.workout_name ?? 'Course libre'}
              <span className="list-row__sub">{weekdayDayMonth(last.started_at.slice(0, 10))}</span>
            </span>
            <span className="list-row__chevron" aria-hidden="true">
              ›
            </span>
          </button>
        </section>
      )}
    </>
  )
}
