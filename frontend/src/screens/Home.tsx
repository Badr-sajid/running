import type { Me } from '../me'
import { readPendingActions, readRuns } from '../data/feelings'
import { useState } from 'react'
import ProposalSheet from '../plan/ProposalSheet'
import type { ProposalOut } from '../data/proposals'
import { useSync } from '../data/sync'
import { useResource } from '../data/useResource'
import { dayMonthLong, distanceName, fullDay, todayIso, weekdayShort } from '../format'
import { useNavigation } from '../shell/navigation'
import PlanCard, { WeekProgress } from '../plan/PlanCard'
import { usePlanState } from '../plan/usePlanState'
import ScreenTitle from '../ui/ScreenTitle'
import Spoken from '../ui/Spoken'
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
  const active = state.data?.card === 'active' ? state.data.active : null
  const subjects = pending.data?.proposals.length ? waiting : null
  return (
    <>
      <SyncIndicator />
      <div className="home-head">
        <p className="date-line">{capitalized(fullDay(todayIso()))}</p>
        <ScreenTitle className="greeting">{`Salut ${me.first_name}`}</ScreenTitle>
      </div>
      <section className="stack-10" aria-label="Séance du jour">
        <div className="row-between">
          <h2 className="section-label">Séance du jour</h2>
          {active && (
            <button
              type="button"
              className="icon-button--calendar"
              aria-label="Voir le plan actuel"
              onClick={() => push(`plan-view:${active.plan_id}`)}
            >
              <CalendarIcon />
            </button>
          )}
        </div>
        {state.data && <PlanCard state={state.data} onChange={state.reload} />}
        {(last || subjects) && (
          <ul className="list">
            {last && (
              <li>
                <button type="button" className="list-row" onClick={() => push(`run:${last.icu_activity_id}`)}>
                  <span className="list-row__label">Dernier feedback</span>
                  <span className="list-row__value">
                    {last.workout_name ?? 'Course libre'} · {weekdayShort(last.started_at.slice(0, 10))}
                    <span aria-hidden="true">›</span>
                  </span>
                </button>
              </li>
            )}
            {subjects && (
              <li>
                <button type="button" className="list-row" onClick={() => setOpened(subjects)}>
                  <span className="pending-row__dot" aria-hidden="true" />
                  <span className="list-row__label">Proposition en attente</span>
                  <span className="list-row__value">
                    {subjects.subject}
                    <span aria-hidden="true">›</span>
                  </span>
                </button>
              </li>
            )}
          </ul>
        )}
      </section>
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
      {active && (
        <div className="stack-10">
          {active.week_total > 0 && (
            <div className="week-card">
              <div className="row-between">
                <span>Cette semaine</span>
                <b>
                  {active.week_done} / {active.week_total} séances
                </b>
              </div>
              <WeekProgress done={active.week_done} total={active.week_total} />
            </div>
          )}
          <div className="week-card">
            <div className="row-between">
              <span>
                {active.goal_distance_m ? `${distanceName(active.goal_distance_m)} · ` : 'Objectif · '}
                {dayMonthLong(active.target_day)}
              </span>
              <b>
                <Spoken
                  said={
                    active.days_to_goal > 0
                      ? { text: `J-${active.days_to_goal}`, spoken: `dans ${active.days_to_goal} jours` }
                      : active.days_to_goal === 0
                        ? { text: 'Aujourd’hui', spoken: 'aujourd’hui' }
                        : { text: 'Passée', spoken: 'passée' }
                  }
                />
              </b>
            </div>
          </div>
        </div>
      )}
    </>
  )
}

function CalendarIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <rect x="3" y="5" width="18" height="16" rx="3" />
      <path d="M3 10h18M8 3v4M16 3v4" />
    </svg>
  )
}

const capitalized = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
