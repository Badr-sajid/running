import { readAiCost } from '../data/plans'
import { useResource } from '../data/useResource'
import type { Me } from '../me'
import { useNavigation } from '../shell/navigation'
import ListRow from '../ui/ListRow'
import ScreenTitle from '../ui/ScreenTitle'
import FirstNameForm from './FirstNameForm'

const euros = (value: number) =>
  value.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR', minimumFractionDigits: 2 })

export default function Profile({ me }: { me: Me }) {
  const { push } = useNavigation()
  const cost = useResource('ai-cost', readAiCost)
  return (
    <>
      <ScreenTitle>Profil</ScreenTitle>
      <ul className="list">
        <ListRow label="Prénom" value={me.first_name ?? ''} onPress={() => push('profile/first-name')} />
      </ul>
      {cost.data && (
        <section className="section" aria-labelledby="ai-cost">
          <h2 id="ai-cost" className="section-label">
            Coût de l’IA ce mois-ci
          </h2>
          <p className="body">
            {euros(cost.data.month_eur)} sur un budget de {euros(cost.data.budget_eur)}
          </p>
          {cost.data.alert && (
            <p className="banner banner--warning">
              <span aria-hidden="true">⚠️ </span>
              <span className="visually-hidden">Attention : </span>
              Plus de 80 % du budget du mois est utilisé. Rien n’est bloqué.
            </p>
          )}
        </section>
      )}
    </>
  )
}

type EditProps = { me: Me; onBack: () => void; onSaved: (me: Me) => void }

export function EditFirstName({ me, onBack, onSaved }: EditProps) {
  return (
    <>
      <div className="screen-header">
        <button type="button" className="back-link" onClick={onBack}>
          ‹ Profil
        </button>
        <ScreenTitle>Prénom</ScreenTitle>
      </div>
      <FirstNameForm initial={me.first_name ?? ''} action="Enregistrer" onSaved={onSaved} />
    </>
  )
}
