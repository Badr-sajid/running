import { useState } from 'react'
import { ApiError } from '../data/http'
import { regeneratePlan, type PlanStateOut, type WorkoutSummary } from '../data/plans'
import { fullDay, km, minutes, weekdayDayMonth } from '../format'
import { useSync } from '../data/sync'
import { useNavigation } from '../shell/navigation'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'
import Spoken from '../ui/Spoken'
import { KIND_NAMES, STEP_NAMES } from './names'

function Figures({ workout }: { workout: WorkoutSummary }) {
  return (
    <p className="meta">
      {km(workout.distance_m)} · <Spoken said={minutes(workout.duration_s)} />
    </p>
  )
}

// The Épreuve is past, its run not here yet: 3 days at most (story 5.3, UX-DR30).
function AwaitingRace({ onGoal }: { onGoal: () => void }) {
  const { running, refresh } = useSync()
  return (
    <section className="card" aria-labelledby="plan-card">
      <h2 id="plan-card" className="card__title">
        J’attends ta dernière course
      </h2>
      <p className="body">Dès que ta montre l’a envoyée, ton chrono s’affiche et ton Plan se termine.</p>
      <SecondaryButton onPress={refresh} busy={running}>
        {running ? 'Synchro…' : 'Rafraîchir'}
      </SecondaryButton>
      <PrimaryButton onPress={onGoal}>Définir un objectif</PrimaryButton>
    </section>
  )
}

// The week in segments (UX-DR29): one per Séance, lit once réalisée; a Course libre
// never counts.
function WeekProgress({ done, total }: { done: number; total: number }) {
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
        <section className="card" aria-labelledby="plan-card">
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
        <section className="card" aria-labelledby="plan-card">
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
        <section className="card" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            Plan proposé à relire
          </h2>
          <p className="body">Ton Plan est prêt : relis-le avant de le valider.</p>
          <PrimaryButton onPress={() => push(`plan-view:${state.proposed_plan_id}`)}>Relire le plan</PrimaryButton>
        </section>
      )
    case 'active': {
      const a = state.active!
      const today = a.today
      if (a.awaiting_race) return <AwaitingRace onGoal={() => push('goal')} />
      return (
        <section className="card" aria-labelledby="plan-card">
          {today ? (
            <>
              <p className="section-label">Aujourd’hui · {KIND_NAMES[today.kind]}</p>
              <h2 id="plan-card" className="card__title">
                {today.name}
              </h2>
              <p className="body">{today.purpose}</p>
              <Figures workout={today} />
              {today.cap_warning && (
                <p className="cap-warning">
                  <span aria-hidden="true">⚠️ </span>
                  {today.cap_warning}
                </p>
              )}
              <p className="meta">{today.status === 'done' ? 'Course reçue' : 'En attente de la course'}</p>
              <PrimaryButton onPress={() => push(`workout:${today.id}`)}>Voir la séance</PrimaryButton>
            </>
          ) : (
            <>
              <h2 id="plan-card" className="card__title">
                Repos
              </h2>
              {a.next ? (
                <button type="button" className="list-row" onClick={() => push(`workout:${a.next!.id}`)}>
                  <span className="list-row__label">
                    Prochaine séance : {a.next.name}
                    <span className="list-row__sub">{weekdayDayMonth(a.next.day)}</span>
                    {a.next.cap_warning && (
                      <span className="cap-warning">
                        <span aria-hidden="true">⚠️ </span>
                        {a.next.cap_warning}
                      </span>
                    )}
                  </span>
                  <span className="list-row__chevron" aria-hidden="true">
                    ›
                  </span>
                </button>
              ) : (
                <p className="body">Plus de séance prévue.</p>
              )}
            </>
          )}
          {a.week_total > 0 && <WeekProgress done={a.week_done} total={a.week_total} />}
          <p className="meta">
            {a.days_to_goal > 0 ? `J-${a.days_to_goal} avant ton objectif` : 'C’est le jour de ton objectif'}
          </p>
          <SecondaryButton onPress={() => push(`plan-view:${a.plan_id}`)}>
            <span aria-hidden="true">📅 </span>Plan actuel
          </SecondaryButton>
          <Revision state={state} />
        </section>
      )
    }
    case 'suspended': {
      const p = state.suspended!
      return (
        <section className="card" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            Plan en pause
          </h2>
          <p className="body">{p.reason}</p>
          <p className="meta">Depuis le {fullDay(p.since)}. Aucune séance sur ta montre.</p>
          {p.consult && <p className="meta">{p.consult}</p>}
          <SecondaryButton onPress={() => push(`plan-view:${p.plan_id}`)}>
            <span aria-hidden="true">📅 </span>Plan actuel
          </SecondaryButton>
          <Revision state={state} />
          <PrimaryButton onPress={() => push('goal')}>Nouvel objectif</PrimaryButton>
        </section>
      )
    }
    case 'stopped':
      return (
        <section className="card" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            {state.stopped_finished ? 'Plan terminé' : state.stopped_expired ? 'Plan annulé' : 'Plan arrêté'}
          </h2>
          <p className="body">
            {state.stopped_finished
              ? 'Toutes ses séances sont passées. Prochaine étape : un nouvel objectif.'
              : state.stopped_expired
                ? 'La date de ton objectif est passée pendant la pause. Son bilan est prêt.'
                : 'Ton calendrier ne garde aucune séance de ce Plan.'}
          </p>
          {state.stopped_plan_id && (
            <SecondaryButton onPress={() => push(`review:${state.stopped_plan_id}`)}>{reviewLabel}</SecondaryButton>
          )}
          <PrimaryButton onPress={() => push('goal')}>Définir un objectif</PrimaryButton>
        </section>
      )
    default:
      return (
        <section className="card" aria-labelledby="plan-card">
          <h2 id="plan-card" className="card__title">
            Pas encore de plan
          </h2>
          <p className="body">Donne ta distance, ton chrono et ta date : le Plan est construit depuis ton Profil.</p>
          <PrimaryButton onPress={() => push('goal')}>Définir un objectif</PrimaryButton>
        </section>
      )
  }
}
