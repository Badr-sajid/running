import { useState, type ReactNode } from 'react'
import { ApiError } from '../data/http'
import { requestRevision, type PlanStateOut } from '../data/plans'
import { fullDay } from '../format'
import { useNavigation } from '../shell/navigation'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'

type Props = { plan: NonNullable<PlanStateOut['suspended']>; revision: ReactNode }

// « Plan en pause » + raison + « Reprendre » (EXPERIENCE.md § Accueil et hub Plan).
export default function SuspendedCard({ plan, revision }: Props) {
  const { push } = useNavigation()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function resume() {
    setBusy(true)
    setError(null)
    try {
      const started = await requestRevision()
      push(started.status === 'proposed' ? `plan-view:${started.plan_id}` : `generating:${started.plan_id}`)
    } catch (e) {
      // « Ta date est trop proche pour reprendre » (story 7.7) is read on the Plan actuel.
      if (e instanceof ApiError && e.code === 'RECOVERY_TOO_LATE') push(`plan-view:${plan.plan_id}`)
      else setError(e instanceof ApiError && e.detail ? e.detail : 'Rien n’a été enregistré. Réessaie.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card card--hero" aria-labelledby="plan-card">
      <h2 id="plan-card" className="card__title">
        Plan en pause
      </h2>
      <p className="body">{plan.reason}</p>
      <p className="meta">Depuis le {fullDay(plan.since)}. Aucune séance sur ta montre.</p>
      {plan.consult && <p className="meta">{plan.consult}</p>}
      {error && (
        <p className="field__error" role="alert">
          {error}
        </p>
      )}
      {revision ?? null}
      <PrimaryButton onPress={resume} busy={busy}>
        Reprendre
      </PrimaryButton>
      <SecondaryButton onPress={() => push(`plan-view:${plan.plan_id}`)}>Voir le plan</SecondaryButton>
    </section>
  )
}
