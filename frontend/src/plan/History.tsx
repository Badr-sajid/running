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
        <p className="meta">Touche un plan pour revoir son bilan.</p>
      </div>
      {past.data && past.data.length === 0 && <p className="body">Ton premier bilan arrivera à la fin de ce plan.</p>}
      {past.data && past.data.length > 0 && (
        <ul className="list">
          {past.data.map((p) => (
            <li key={p.plan_id}>
              <button type="button" className="list-row" onClick={() => push(`review:${p.plan_id}`)}>
                <span className="list-row__label">
                  {p.race ? 'Épreuve' : 'Date cible'} · {distanceName(p.goal_distance_m)}
                  <span className="list-row__sub">
                    {dayMonthYear(p.first_day)} – {dayMonthYear(p.last_day)} · {p.weeks} semaines
                  </span>
                </span>
                <span className="badge">{p.ended === 'finished' ? 'terminé' : 'annulé'}</span>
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
