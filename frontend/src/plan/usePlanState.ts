import { useEffect } from 'react'
import { readPlanState } from '../data/plans'
import { useResource } from '../data/useResource'

const POLL_MS = 3000

// The card state of the Accueil and the Plan hub; read again while a Plan is generated.
export function usePlanState() {
  const state = useResource('plan-state', readPlanState)
  const generating = state.data?.card === 'generating'
  useEffect(() => {
    if (!generating) return
    const timer = setInterval(state.reload, POLL_MS)
    return () => clearInterval(timer)
  }, [generating, state.reload])
  return state
}
