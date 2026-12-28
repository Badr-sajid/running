import { useState } from 'react'
import { ApiError } from '../data/http'
import { regeneratePlan, type PlanStateOut } from '../data/plans'
import { fullDay } from '../format'
import { useSync } from '../data/sync'
import { useNavigation } from '../shell/navigation'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'
import { STEP_NAMES } from './names'
import { StatGroup, StateBadge, TypeChip, WhyLine } from './SeanceParts'
import Suspended from './SuspendedCard'

// The Épreuve is past, its run not here yet: 3 days at most (story 5.3, UX-DR30).
function AwaitingRace({ onGoal }: { onGoal: () => void }) {
  const { running, refresh } = useSync()
  return (
    <section className="card card--hero" aria-labelledby="plan-card">
      <h2 id="plan-card" className="card__title">
        J’attends ta dernière course
      </h2>
      <p className="body">Ouvre HealthFit pour l’envoyer, puis rafraîchis. Je fais ton bilan ensuite.</p>
      <PrimaryButton onPress={refresh} busy={running}>
        {running ? 'Synchro…' : 'Rafraîchir'}
      </PrimaryButton>
      <SecondaryButton onPress={onGoal}>Définir un objectif</SecondaryButton>
    </section>
  )
}

// The week in segments (UX-DR29): one per Séance, lit once réalisée; a Course libre
// never counts.
export function WeekProgress({ done, total }: { done: number; total: number }) {
  return (
    <div className="week-progress" role="img" aria-label={`${done} séance${done > 1 ? 's' : ''} réalisée${done > 1 ? 's' : ''} sur ${total} cette semaine`}>
      {Array.from({ length: total }, (_, i) => (
        <span key={i} className={`week-progress__segment${i < done ? ' week-progress__segment--done' : ''}`} />
      ))}
    </div>
  )
}

// « Revoir le plan » (story 7.3): the current Plan goes on while it is generated.
function Revision({ state }: { state: PlanStateOut }) {
  const { push } = useNavigation()
  const r = state.revision
  if (!r) return null
  if (r.status === 'proposed')
    return (
      <PrimaryButton onPress={() => push(`plan-view:${r.plan_id}`)}>
        {state.card === 'suspended' ? 'Relire la reprise' : 'Relire la révision'}
      </PrimaryButton>
    )
  return (
    <button type="button" className="list-row" onClick={() => push(`generating:${r.plan_id}`)}>
      <span className="list-row__label">{r.status === 'failed' ? 'Révision non créée' : 'Révision en cours…'}</span>
      <span className="list-row__chevron" aria-hidden="true">
        ›
      </span>
    </button>
  )
}

// The one card of the Accueil and of the Plan hub, chosen by the server (AR38, UX-DR30).
type CardProps = {
  state: PlanStateOut
  onChange: () => void
  // « Voir ton bilan » on the Accueil, « Bilan de ton plan » in the Plan hub (UX-DR6)
  reviewLabel?: string
}

export default function PlanCard({ state, onChange, reviewLabel = 'Voir ton bilan' }: CardProps) {
  const { push } = useNavigation()
  const [error, setError] = useState<string | null>(null)

  async function retry(planId: string) {
    setError(null)
    try {
      const started = await regeneratePlan(planId)
      onChange()
      push(`generating:${started.plan_id}`)
    } catch (e) {
      setError(e instanceof ApiError && e.detail ? e.detail : 'Rien n’a démarré : réessaie dans un instant.')
    }
  }

  switch (state.card) {
    case 'generating': {
      const g = state.generating!
      return (
        <section className="card card--hero" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            Plan en préparation
          </h2>
          <p className="body">{g.step ? `${STEP_NAMES[g.step]} ✓` : 'Lecture de ton Profil…'}</p>
          <SecondaryButton onPress={() => push(`generating:${g.plan_id}`)}>Voir l’avancement</SecondaryButton>
        </section>
      )
    }
    case 'failed': {
      const f = state.failed!
      return (
        <section className="card card--hero" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            {f.guard ? 'Plan impossible' : 'Le Plan n’a pas pu être créé'}
          </h2>
          <p className="body">{f.message}</p>
          {error && <p className="field__error">{error}</p>}
          {f.guard ? (
            <PrimaryButton onPress={() => push('goal')}>Modifier l’objectif</PrimaryButton>
          ) : (
            <PrimaryButton onPress={() => retry(f.plan_id)}>Réessayer</PrimaryButton>
          )}
        </section>
      )
    }
    case 'proposed':
      return (
        <section className="card card--hero" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            Plan proposé à relire
          </h2>
          <p className="body">Ton plan est prêt : relis-le avant de le valider.</p>
          <PrimaryButton onPress={() => push(`plan-view:${state.proposed_plan_id}`)}>Relire</PrimaryButton>
        </section>
      )
    case 'active': {
      const a = state.active!
      const today = a.today
      if (a.awaiting_race) return <AwaitingRace onGoal={() => push('goal')} />
      if (today)
        return (
          <section className="card card--hero" aria-labelledby="plan-card">
            <div className="chips-row">
              <TypeChip kind={today.kind} />
              <StateBadge status={today.status} isToday />
            </div>
            <h2 id="plan-card" className="card__title">
              {today.name}
            </h2>
            <p className="body">{today.purpose}</p>
            <StatGroup workout={today} />
            {today.cap_warning && (
              <p className="cap-warning">
                <span aria-hidden="true">⚠️ </span>
                {today.cap_warning}
              </p>
            )}
            <WhyLine why={today.why} />
            <PrimaryButton onPress={() => push(`workout:${today.id}`)}>Voir le détail</PrimaryButton>
            <Revision state={state} />
          </section>
        )
      return (
        <section className="card card--hero" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            Repos
          </h2>
          {a.next ? (
            <>
              <p className="body">Pas de séance aujourd’hui : le repos fait partie du plan.</p>
              <div className="next-up">
                <p className="section-label">Prochaine séance · {fullDay(a.next.day)}</p>
                <TypeChip kind={a.next.kind} />
                <p className="name-sm">{a.next.name}</p>
                <StatGroup workout={a.next} />
                {a.next.cap_warning && (
                  <p className="cap-warning">
                    <span aria-hidden="true">⚠️ </span>
                    {a.next.cap_warning}
                  </p>
                )}
              </div>
              <PrimaryButton onPress={() => push(`workout:${a.next!.id}`)}>Voir le détail</PrimaryButton>
            </>
          ) : (
            <p className="body">Plus de séance prévue.</p>
          )}
          <Revision state={state} />
        </section>
      )
    }
    case 'suspended': {
      const p = state.suspended!
      return <Suspended plan={p} revision={<Revision state={state} />} />
    }
    case 'stopped':
      return (
        <section className="card card--hero" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            {state.stopped_finished ? 'Plan terminé' : 'Plan arrêté'}
          </h2>
          <p className="body">
            {state.stopped_finished
              ? 'Toutes ses séances sont passées. Prochaine étape : un nouvel objectif.'
              : state.stopped_expired
                ? 'La date de ton objectif est passée pendant la pause. Son bilan est prêt.'
                : 'Ton calendrier ne garde aucune séance de ce Plan.'}
          </p>
          {state.stopped_plan_id ? (
            <>
              <PrimaryButton onPress={() => push(`review:${state.stopped_plan_id}`)}>{reviewLabel}</PrimaryButton>
              <SecondaryButton onPress={() => push('goal')}>Définir un objectif</SecondaryButton>
            </>
          ) : (
            <PrimaryButton onPress={() => push('goal')}>Définir un objectif</PrimaryButton>
          )}
        </section>
      )
    default:
      return (
        <section className="card card--hero" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            Pas de plan en cours
          </h2>
          <p className="body">Donne ta distance, ton chrono et ta date : ton plan part de ton Profil coureur.</p>
          <PrimaryButton onPress={() => push('goal')}>Définir un objectif</PrimaryButton>
        </section>
      )
  }
}
