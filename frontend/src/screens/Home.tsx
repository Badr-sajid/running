import type { Me } from '../me'
import { readPendingActions, readRuns } from '../data/feelings'
import { useState } from 'react'
import ProposalSheet from '../plan/ProposalSheet'
import type { ProposalOut } from '../data/proposals'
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
  const pending = useResource('pending-actions', readPendingActions)
  const [opened, setOpened] = useState<ProposalOut | null>(null)
  const waiting = pending.data?.proposals.find((p) => !p.auto_open)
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
      {waiting && (
        <section className="section" aria-labelledby="waiting-proposal">
          <h2 id="waiting-proposal" className="section-label">
            Proposition en attente
          </h2>
          <button type="button" className="list-row" onClick={() => setOpened(waiting)}>
            <span className="list-row__label">{waiting.subject}</span>
            <span className="list-row__chevron" aria-hidden="true">
              ›
            </span>
          </button>
        </section>
      )}
      {opened && (
        <ProposalSheet
          proposal={opened}
          onDone={() => {
            setOpened(null)
            pending.reload()
            state.reload()
          }}
          onLater={() => setOpened(null)}
        />
      )}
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
