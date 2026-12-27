import { useState } from 'react'
import { correctThreshold, readThreshold } from '../data/api'
import { formError, THRESHOLD_IMPOSSIBLE } from '../data/causes'
import { offlineReason, useConnection } from '../data/connection'
import { useResource } from '../data/useResource'
import { dayMonthYear, pace, parsePace } from '../format'
import BackLink from '../ui/BackLink'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'
import SecondaryButton from '../ui/SecondaryButton'
import Spoken from '../ui/Spoken'
import TextField from '../ui/TextField'

// Profil coureur › Seuil d'allure: the value in force, its date, the changes with their
// reason, and « Corriger » (FR-23, UX-DR13).
export default function PaceThreshold({ onBack }: { onBack: () => void }) {
  const { reach } = useConnection()
  const threshold = useResource('pace-threshold', readThreshold)
  const [editing, setEditing] = useState(false)
  const [typed, setTyped] = useState('')
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)
  const [done, setDone] = useState(false)
  const data = threshold.data

  const value = parsePace(typed)
  const plausible = data && value !== null && value >= data.min_s_per_km && value <= data.max_s_per_km
  const typedError = typed.trim() && !plausible ? THRESHOLD_IMPOSSIBLE : undefined

  async function confirm() {
    if (value === null) return
    setBusy(true)
    setFailure(null)
    try {
      threshold.replace(await correctThreshold(value))
      setEditing(false)
      setTyped('')
      setDone(true)
    } catch (error) {
      setFailure(formError(error)) // the old value stays in force
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="screen-header">
        <BackLink to="Profil coureur" onBack={onBack} />
        <ScreenTitle>Seuil d&apos;allure</ScreenTitle>
        <p className="sub">L&apos;allure que tu peux tenir longtemps en restant régulier.</p>
      </div>
      {!data ? (
        <p role="status" className="body">
          {threshold.failed ? 'Ton seuil n’a pas pu être lu.' : 'Lecture de ton seuil…'}
        </p>
      ) : (
        <>
          {data.in_force ? (
            <div>
              <p className="metric-xl">
                <Spoken said={{ text: pace(data.in_force.s_per_km).text.replace(' /km', ''), spoken: pace(data.in_force.s_per_km).spoken }} />
                <small aria-hidden="true">/km</small>
              </p>
              <p className="meta">en vigueur depuis le {dayMonthYear(data.in_force.effective_from)}</p>
            </div>
          ) : (
            <p className="body">Pas encore de seuil en vigueur.</p>
          )}
          {done && (
            <p role="status" className="banner">
              Tes séances changent à partir de demain.
            </p>
          )}
          <section className="section" aria-labelledby="changes">
            <h2 id="changes" className="section-label">
              Changements
            </h2>
            <ul className="list">
              {data.history.map((change, index) => (
                <li key={index} className="list-row list-row--static">
                  <span className="list-row__label">
                    <Spoken said={pace(change.s_per_km)} />
                    <span className="list-row__sub">{change.reason}</span>
                  </span>
                  <span className="list-row__value">{dayMonthYear(change.effective_from)}</span>
                </li>
              ))}
            </ul>
          </section>
          {editing ? (
            <>
              <TextField
                label="Nouveau seuil (min/km)"
                value={typed}
                onChange={setTyped}
                placeholder="Ex. : 4:45"
                inputMode="decimal"
                error={typedError}
              />
              {failure && (
                <p role="alert" className="banner banner--warning">
                  {failure}
                </p>
              )}
              <PrimaryButton
                onPress={() => void confirm()}
                busy={busy}
                disabledReason={offlineReason(reach) ?? (!typed.trim() ? 'Saisis ton nouveau seuil.' : typedError)}
              >
                {busy ? 'Enregistrement…' : 'Confirmer'}
              </PrimaryButton>
              <SecondaryButton
                onPress={() => {
                  setEditing(false)
                  setTyped('')
                  setFailure(null)
                }}
              >
                Annuler
              </SecondaryButton>
            </>
          ) : (
            <SecondaryButton
              onPress={() => {
                setEditing(true)
                setDone(false)
              }}
              disabledReason={offlineReason(reach)}
            >
              Corriger
            </SecondaryButton>
          )}
        </>
      )}
    </>
  )
}
