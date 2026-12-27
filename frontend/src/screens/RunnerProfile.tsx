import { readProfile, type ProfileFields } from '../data/api'
import { useResource } from '../data/useResource'
import { dayMonth, dayMonthYear, pace } from '../format'
import Imported from '../profile/Imported'
import { useNavigation } from '../shell/navigation'
import BackLink from '../ui/BackLink'
import { dayName } from '../days'
import ListRow from '../ui/ListRow'
import ScreenTitle from '../ui/ScreenTitle'
import SecondaryButton from '../ui/SecondaryButton'

function Static({ label, value }: { label: string; value: string }) {
  return (
    <li className="list-row list-row--static">
      <span className="list-row__label">{label}</span>
      <span className="list-row__value">{value}</span>
    </li>
  )
}

const periods = (fields: ProfileFields) =>
  (fields.unavailabilities ?? []).map(
    (u) => `${dayMonth(u.start_on)} – ${dayMonthYear(u.end_on)}${u.note ? ` (${u.note})` : ''}`,
  )

// Plan › Profil coureur: read whenever wanted, details editable without validating
// again (FR-3, UX-DR12).
export default function RunnerProfile({ onBack }: { onBack: () => void }) {
  const { push } = useNavigation()
  const profile = useResource('runner-profile', readProfile)
  const data = profile.data
  const threshold = data?.threshold_in_force
  const fields = data?.profile

  return (
    <>
      <div className="screen-header">
        <BackLink to="Plan" onBack={onBack} />
        <ScreenTitle>Profil coureur</ScreenTitle>
      </div>
      {!data ? (
        <p role="status" className="body">
          {profile.failed ? 'Ton profil n’a pas pu être lu.' : 'Lecture de ton profil…'}
        </p>
      ) : (
        <>
          <ul className="list">
            <ListRow
              label="Seuil d'allure"
              value={threshold ? `${pace(threshold.s_per_km).text} · depuis le ${dayMonth(threshold.effective_from)}` : 'à saisir'}
              spokenValue={threshold ? `${pace(threshold.s_per_km).spoken}, depuis le ${dayMonth(threshold.effective_from)}` : undefined}
              onPress={() => push('plan/threshold')}
            />
          </ul>
          <Imported profile={data} />
          {fields && (
            <section className="section" aria-labelledby="details">
              <h2 id="details" className="section-label">
                Blessures et disponibilités
              </h2>
              <ul className="list">
                <Static label="Blessures actuelles" value={fields.injuries_current || 'Aucune'} />
                <Static label="Blessures passées" value={fields.injuries_past || 'Aucune'} />
                <Static label="Jours disponibles" value={fields.available_days.map(dayName).join(', ')} />
                <Static label="Sortie longue" value={dayName(fields.long_run_day)} />
                <Static label="Indisponibilités" value={periods(fields).join(' · ') || 'Aucune'} />
              </ul>
              <SecondaryButton onPress={() => push('plan/profile-details')}>Modifier</SecondaryButton>
            </section>
          )}
        </>
      )}
    </>
  )
}
