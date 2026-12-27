import { useRef, useState } from 'react'
import { readProfile, validateProfile, type ProfileOut } from '../data/api'
import { formError, THRESHOLD_IMPOSSIBLE, THRESHOLD_MISSING } from '../data/causes'
import { offlineReason, useConnection } from '../data/connection'
import { useResource } from '../data/useResource'
import { paceInput, parsePace } from '../format'
import DetailsFields from '../profile/DetailsFields'
import { draftFrom, draftProblem, fieldsFrom } from '../profile/draft'
import Imported from '../profile/Imported'
import BackLink from '../ui/BackLink'
import ConnectionBanner from '../ui/ConnectionBanner'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'
import TextField from '../ui/TextField'

function thresholdHelp(profile: ProfileOut): string {
  const proposal = profile.threshold_proposal
  if (!proposal || proposal.s_per_km === null) {
    return 'Pas assez de courses récentes pour l’estimer. Saisis ton seuil pour continuer.'
  }
  const span = proposal.reason.includes('12 derniers mois') ? '12 derniers mois' : '16 dernières semaines'
  return `Estimé sur tes ${span}. L’allure que tu peux tenir longtemps en restant régulier. Confirme-la ou corrige-la : toutes tes allures en dépendent.`
}

// Onboarding: imported values read-only, the threshold to confirm, what the import does
// not know; « Valider mon profil » saves both at once (FR-2, AD-27).
export default function RunnerProfileForm({ onValidated, onBack }: { onValidated: () => void; onBack: () => void }) {
  const profile = useResource('runner-profile', readProfile)
  return (
    <main className="screen">
      <ConnectionBanner />
      <div className="screen-header">
        <BackLink to="Import" onBack={onBack} />
        <ScreenTitle>Ton profil coureur</ScreenTitle>
        <p className="sub">Vérifie ce que j&apos;ai importé, complète le reste.</p>
      </div>
      {profile.data ? (
        <Form profile={profile.data} onValidated={onValidated} />
      ) : (
        <p role="status" className="body">
          {profile.failed ? 'Ton profil n’a pas pu être lu.' : 'Lecture de ton profil…'}
        </p>
      )}
    </main>
  )
}

function Form({ profile, onValidated }: { profile: ProfileOut; onValidated: () => void }) {
  const { reach } = useConnection()
  const proposed = profile.threshold_proposal?.s_per_km
  const [threshold, setThreshold] = useState(proposed ? paceInput(proposed) : '')
  const [touched, setTouched] = useState(false)
  const [draft, setDraft] = useState(() => draftFrom(profile.profile))
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)
  const field = useRef<HTMLInputElement>(null)

  const value = parsePace(threshold)
  const plausible =
    value !== null && value >= profile.threshold_min_s_per_km && value <= profile.threshold_max_s_per_km
  const thresholdError = threshold.trim() && !plausible && touched ? THRESHOLD_IMPOSSIBLE : undefined
  const thresholdProblem = !threshold.trim() ? THRESHOLD_MISSING : plausible ? undefined : THRESHOLD_IMPOSSIBLE
  const reason = offlineReason(reach) ?? thresholdProblem ?? draftProblem(draft)

  async function submit() {
    if (value === null) return
    setBusy(true)
    setFailure(null)
    try {
      await validateProfile(fieldsFrom(draft), value)
      onValidated()
    } catch (error) {
      setFailure(formError(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <TextField
        ref={field}
        label="Seuil d'allure (min/km)"
        value={threshold}
        onChange={(typed) => {
          setThreshold(typed)
          setTouched(false)
        }}
        // The error shows once the athlete leaves the field, not while typing.
        onBlur={() => setTouched(true)}
        placeholder="Ex. : 4:45"
        inputMode="decimal"
        help={thresholdHelp(profile)}
        error={thresholdError}
        disabled={reach !== 'online'}
      />
      <Imported profile={profile} />
      <DetailsFields draft={draft} onChange={setDraft} disabled={reach !== 'online'} />
      {failure && (
        <p role="alert" className="banner banner--warning">
          {failure}
        </p>
      )}
      <PrimaryButton
        onPress={() => void submit()}
        busy={busy}
        disabledReason={reason}
        onDisabledPress={() => {
          setTouched(true)
          if (thresholdProblem) field.current?.focus()
        }}
      >
        {busy ? 'Enregistrement…' : 'Valider mon profil'}
      </PrimaryButton>
    </>
  )
}
