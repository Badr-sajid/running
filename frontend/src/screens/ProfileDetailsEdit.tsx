import { useState } from 'react'
import { readProfile, saveProfileDetails, type ProfileOut } from '../data/api'
import { writeCache } from '../data/cache'
import { formError } from '../data/causes'
import { offlineReason, useConnection } from '../data/connection'
import { useResource } from '../data/useResource'
import DetailsFields from '../profile/DetailsFields'
import { draftFrom, draftProblem, fieldsFrom } from '../profile/draft'
import BackLink from '../ui/BackLink'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'

// Injuries and availability, saved without validating the whole profile again (FR-3).
export default function ProfileDetailsEdit({ onBack }: { onBack: () => void }) {
  const profile = useResource('runner-profile', readProfile)
  return (
    <>
      <div className="screen-header">
        <BackLink to="Profil coureur" onBack={onBack} />
        <ScreenTitle>Blessures et disponibilités</ScreenTitle>
      </div>
      {profile.data?.profile ? (
        <Form profile={profile.data} onSaved={onBack} />
      ) : (
        <p role="status" className="body">
          Lecture de ton profil…
        </p>
      )}
    </>
  )
}

function Form({ profile, onSaved }: { profile: ProfileOut; onSaved: () => void }) {
  const { reach } = useConnection()
  const [draft, setDraft] = useState(() => draftFrom(profile.profile))
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)

  async function submit() {
    setBusy(true)
    setFailure(null)
    try {
      writeCache('runner-profile', await saveProfileDetails(fieldsFrom(draft)))
      onSaved()
    } catch (error) {
      setFailure(formError(error))
      setBusy(false)
    }
  }

  return (
    <>
      <DetailsFields draft={draft} onChange={setDraft} disabled={reach !== 'online'} />
      {failure && (
        <p role="alert" className="banner banner--warning">
          {failure}
        </p>
      )}
      <PrimaryButton
        onPress={() => void submit()}
        busy={busy}
        disabledReason={offlineReason(reach) ?? draftProblem(draft)}
      >
        {busy ? 'Enregistrement…' : 'Enregistrer'}
      </PrimaryButton>
    </>
  )
}
