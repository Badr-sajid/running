import { useEffect, useState } from 'react'
import { ApiError } from '../data/http'
import { backToPlan, readPlan, regeneratePlan } from '../data/plans'
import { useResource } from '../data/useResource'
import { STEPS, STEP_NAMES } from '../plan/names'
import { useNavigation } from '../shell/navigation'
import BackLink from '../ui/BackLink'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'

const POLL_MS = 2000

type Props = { planId: string; onBack: () => void; backLabel: string }

// The wait of a generation (FR-5, UX-DR16): the steps done, kept by the server, so a
// closed and reopened app finds the last one (story 3.7).
export default function Generating({ planId, onBack, backLabel }: Props) {
  const { replace } = useNavigation()
  const plan = useResource(`plan:${planId}`, () => readPlan(planId))
  const [error, setError] = useState<string | null>(null)
  const data = plan.data
  const running = !data || data.status === 'generating'

  useEffect(() => {
    if (!running) return
    const timer = setInterval(plan.reload, POLL_MS)
    return () => clearInterval(timer)
  }, [running, plan.reload])

  useEffect(() => {
    if (data?.status === 'proposed') replace(`plan-view:${planId}`)
  }, [data?.status, planId, replace])

  async function retry() {
    setError(null)
    try {
      const started = await regeneratePlan(planId)
      replace(`generating:${started.plan_id}`)
    } catch (e) {
      setError(e instanceof ApiError && e.detail ? e.detail : 'Rien n’a démarré : réessaie dans un instant.')
    }
  }

  async function back() {
    setError(null)
    try {
      await backToPlan(planId)
      onBack()
    } catch {
      setError('Rien n’a été enregistré : réessaie dans un instant.')
    }
  }

  const revising = Boolean(data?.revises_id)
  const done = data?.step ? STEPS.indexOf(data.step as (typeof STEPS)[number]) + 1 : 0
  const guard = data?.error_code?.startsWith('GUARD_')
  return (
    <>
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>
          {data?.status === 'failed'
            ? revising
              ? 'Révision non créée'
              : guard
                ? 'Plan impossible'
                : 'Plan non créé'
            : revising
              ? 'Révision du plan'
              : 'Création du plan'}
        </ScreenTitle>
      </div>
      {data?.status === 'failed' ? (
        <>
          <p className="body">{data.error_message}</p>
          <p className="meta">{revising ? 'Ton Plan actuel n’a pas changé.' : 'Rien n’a été publié.'}</p>
          {error && <p className="field__error">{error}</p>}
          {revising ? (
            <PrimaryButton onPress={back}>Revenir au plan</PrimaryButton>
          ) : guard ? (
            <PrimaryButton onPress={() => replace('goal')}>Modifier l’objectif</PrimaryButton>
          ) : (
            <PrimaryButton onPress={retry}>Réessayer</PrimaryButton>
          )}
        </>
      ) : data?.status === 'abandoned' ? (
        <>
          <p className="body">Ton Plan n’est plus en cours : cette révision est abandonnée.</p>
          <PrimaryButton onPress={onBack}>Revenir</PrimaryButton>
        </>
      ) : (
        <>
          <ol className="steps" aria-live="polite">
            {STEPS.map((step, i) => (
              <li key={step} className={i < done ? 'steps__item steps__item--done' : 'steps__item'}>
                <span className="steps__dot" aria-hidden="true">
                  {i < done ? '✓' : i === done ? '•' : ''}
                </span>
                {STEP_NAMES[step]}
                {i < done && <span className="visually-hidden"> : fait</span>}
                {i === done && <span className="visually-hidden"> : en cours</span>}
              </li>
            ))}
          </ol>
          <p className="body">Tu peux fermer l’app.</p>
        </>
      )}
    </>
  )
}
