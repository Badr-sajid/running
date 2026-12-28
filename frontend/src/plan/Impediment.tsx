import { useState } from 'react'
import { ApiError } from '../data/http'
import { offlineReason, useConnection } from '../data/connection'
import {
  proposeInjury,
  proposeLastMinute,
  readInjury,
  proposeSick,
  readLastMinute,
  readSick,
  type InjuryOut,
  type LastMinuteOut,
  type ProposalOut,
  type SickOut,
} from '../data/proposals'
import { fullDay } from '../format'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'
import ProposalSheet from './ProposalSheet'

// onStop: « Autre › Arrêter le plan », where the Plan can be stopped.
type Props = { onChanged: () => void; onStop?: () => void }
type Step = 'closed' | 'menu' | 'question' | 'sick' | 'sick-today' | 'injury' | 'injury-other'

// « Empêchement » (FR17, UX-DR25): « Dernière minute » names the Séance and asks one
// question, annuler ou déplacer; « Malade » shows the alarm signs, then asks about
// fever. The proposal shows its why before anything changes.
export default function Impediment({ onChanged, onStop }: Props) {
  const { reach } = useConnection()
  const [step, setStep] = useState<Step>('closed')
  const [target, setTarget] = useState<LastMinuteOut | null>(null)
  const [sick, setSick] = useState<SickOut | null>(null)
  const [injury, setInjury] = useState<InjuryOut | null>(null)
  const [proposal, setProposal] = useState<ProposalOut | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  const lastMinute = () => {
    setBusy(true)
    setMessage(null)
    readLastMinute().then(
      (found) => {
        setBusy(false)
        setTarget(found)
        setStep('question')
      },
      () => {
        setBusy(false)
        setMessage('Impossible de lire ta Séance. Réessaie.')
      },
    )
  }
  const sickQuestion = () => {
    setBusy(true)
    setMessage(null)
    readSick().then(
      (found) => {
        setBusy(false)
        setSick(found)
        setStep('sick')
      },
      () => {
        setBusy(false)
        setMessage('Impossible de lire ton Plan. Réessaie.')
      },
    )
  }
  const injuryQuestion = () => {
    setBusy(true)
    setMessage(null)
    readInjury().then(
      (found) => {
        setBusy(false)
        setInjury(found)
        setStep('injury')
      },
      () => {
        setBusy(false)
        setMessage('Impossible de lire ton Plan. Réessaie.')
      },
    )
  }
  const hurt = (level: string) => {
    if (level === 'other') return setStep('injury-other')
    propose(() => proposeInjury(level === 'light' ? 'light' : 'serious'))
  }
  const declare = (fever: boolean, todayChoice: 'shorten' | 'cancel' | null) => {
    if (!fever && todayChoice === null && sick?.today) return setStep('sick-today')
    propose(() => proposeSick(fever, todayChoice))
  }
  const answer = (choice: 'cancel' | 'move') => propose(() => proposeLastMinute(choice))
  const propose = (request: () => Promise<ProposalOut>) => {
    setBusy(true)
    request().then(
      (next) => {
        setBusy(false)
        setProposal(next)
      },
      (error: unknown) => {
        setBusy(false)
        setMessage(error instanceof ApiError && error.detail ? error.detail : 'La proposition n’a pas pu être faite. Réessaie.')
      },
    )
  }
  const close = (said: string | null) => {
    setProposal(null)
    setStep('closed')
    setMessage(said)
    onChanged()
  }
  const w = target?.workout
  return (
    <section className="section" aria-label="Empêchement">
      {message && (
        <p className="meta" role="status">
          {message}
        </p>
      )}
      {step === 'closed' && <SecondaryButton onPress={() => setStep('menu')}>Empêchement</SecondaryButton>}
      {step === 'menu' && (
        <div className="action-bar">
          <SecondaryButton onPress={lastMinute} busy={busy}>
            Dernière minute
          </SecondaryButton>
          <SecondaryButton onPress={sickQuestion} busy={busy}>
            Malade
          </SecondaryButton>
          <SecondaryButton onPress={injuryQuestion} busy={busy}>
            Blessé
          </SecondaryButton>
          <SecondaryButton onPress={() => setStep('closed')}>Fermer</SecondaryButton>
        </div>
      )}
      {step === 'question' && (
        <div className="action-bar">
          {w ? (
            <>
              <p className="body">
                « {w.name} » du {fullDay(w.day)} : l’annuler ou la déplacer ?
              </p>
              <PrimaryButton onPress={() => answer('cancel')} busy={busy} disabledReason={offlineReason(reach)}>
                L’annuler
              </PrimaryButton>
              <SecondaryButton onPress={() => answer('move')}>La déplacer</SecondaryButton>
            </>
          ) : (
            <p className="body">{target?.none_reason}</p>
          )}
          <SecondaryButton onPress={() => setStep('closed')}>Fermer</SecondaryButton>
        </div>
      )}
      {step === 'sick' && sick && (
        <div className="action-bar">
          <p className="banner banner--warning" role="note">
            {sick.alarm_signs}
          </p>
          <p className="body">As-tu de la fièvre, ou des symptômes sous le cou (toux, courbatures, ventre) ?</p>
          <PrimaryButton onPress={() => declare(true, null)} busy={busy} disabledReason={offlineReason(reach)}>
            Oui
          </PrimaryButton>
          <SecondaryButton onPress={() => declare(false, null)}>Non</SecondaryButton>
          <SecondaryButton onPress={() => setStep('closed')}>Fermer</SecondaryButton>
        </div>
      )}
      {step === 'sick-today' && sick?.today && (
        <div className="action-bar">
          <p className="body">« {sick.today.name} » aujourd’hui : la raccourcir d’un tiers en footing, ou l’annuler ?</p>
          <PrimaryButton onPress={() => declare(false, 'shorten')} busy={busy} disabledReason={offlineReason(reach)}>
            La raccourcir
          </PrimaryButton>
          <SecondaryButton onPress={() => declare(false, 'cancel')}>L’annuler</SecondaryButton>
          <SecondaryButton onPress={() => setStep('closed')}>Fermer</SecondaryButton>
        </div>
      )}
      {step === 'injury' && injury && (
        <fieldset className="action-bar">
          <legend className="body">Ta douleur est…</legend>
          {injury.levels.map((level) => (
            <div key={level.value} className="field">
              <SecondaryButton onPress={() => hurt(level.value)} busy={busy}>
                {level.label}
              </SecondaryButton>
              <p className="meta">{level.criteria}</p>
            </div>
          ))}
          <SecondaryButton onPress={() => setStep('closed')}>Fermer</SecondaryButton>
        </fieldset>
      )}
      {step === 'injury-other' && (
        <div className="action-bar">
          <p className="body">Mettre ton Plan en pause, ou l’arrêter ?</p>
          <PrimaryButton onPress={() => propose(() => proposeInjury('suspend'))} busy={busy} disabledReason={offlineReason(reach)}>
            Mettre en pause
          </PrimaryButton>
          {onStop ? (
            <SecondaryButton
              onPress={() => {
                setStep('closed')
                onStop()
              }}
            >
              Arrêter le plan
            </SecondaryButton>
          ) : (
            <p className="meta">Pour l’arrêter : Plan › Arrêter le plan.</p>
          )}
          <SecondaryButton onPress={() => setStep('closed')}>Fermer</SecondaryButton>
        </div>
      )}
      {proposal && (
        <ProposalSheet
          proposal={proposal}
          onDone={(said) => close(said)}
          onLater={() => close('Proposition en attente : retrouve-la sur l’Accueil jusqu’à minuit.')}
        />
      )}
    </section>
  )
}
