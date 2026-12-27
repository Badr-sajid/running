import type { Me } from '../me'
import { useNavigation } from '../shell/navigation'
import ListRow from '../ui/ListRow'
import ScreenTitle from '../ui/ScreenTitle'
import FirstNameForm from './FirstNameForm'

export default function Profile({ me }: { me: Me }) {
  const { push } = useNavigation()
  return (
    <>
      <ScreenTitle>Profil</ScreenTitle>
      <ul className="list">
        <ListRow label="Prénom" value={me.first_name ?? ''} onPress={() => push('profile/first-name')} />
      </ul>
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
