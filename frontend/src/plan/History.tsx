import { readPlanHistory } from '../data/plans'
import { useResource } from '../data/useResource'
import { dayMonthYear, distanceName } from '../format'
import { useNavigation } from '../shell/navigation'
import BackLink from '../ui/BackLink'
import ScreenTitle from '../ui/ScreenTitle'

type Props = { onBack: () => void; backLabel: string }

// Plan › Historique (story 5.5, FR8): the closed Plans, newest first; a row opens
// its Bilan.
export default function History({ onBack, backLabel }: Props) {
  const { push } = useNavigation()
  const past = useResource('plan-history', readPlanHistory)
  return (
    <>
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>Historique</ScreenTitle>
      </div>
      {past.data && past.data.length === 0 && (
        <section className="section">
          <p className="body">Aucun Plan terminé pour l’instant.</p>
          <p className="meta">Chaque Plan terminé ou arrêté viendra ici, avec son Bilan.</p>
        </section>
      )}
      {past.data && past.data.length > 0 && (
        <ul className="list">
          {past.data.map((p) => (
            <li key={p.plan_id}>
              <button type="button" className="list-row" onClick={() => push(`review:${p.plan_id}`)}>
                <span className="list-row__label">
                  {p.race ? 'Épreuve' : 'Date cible'} · {distanceName(p.goal_distance_m)}
                  <span className="list-row__sub">
                    {dayMonthYear(p.first_day)} – {dayMonthYear(p.last_day)} · {p.weeks} semaines ·{' '}
                    {p.ended === 'finished' ? 'terminé' : 'arrêté'}
                  </span>
                </span>
                <span className="list-row__chevron" aria-hidden="true">
                  ›
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
