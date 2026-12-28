import { useState } from 'react'
import { ApiError } from '../data/http'
import { offlineReason, useConnection } from '../data/connection'
import { proposeLastMinute, readLastMinute, type LastMinuteOut, type ProposalOut } from '../data/proposals'
import { fullDay } from '../format'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'
import ProposalSheet from './ProposalSheet'

type Props = { onChanged: () => void }
type Step = 'closed' | 'menu' | 'question'

// « Empêchement » (FR17, UX-DR25): « Dernière minute » names the Séance and asks one
// question, annuler ou déplacer; the proposal shows its why before anything changes.
export default function Impediment({ onChanged }: Props) {
  const { reach } = useConnection()
  const [step, setStep] = useState<Step>('closed')
  const [target, setTarget] = useState<LastMinuteOut | null>(null)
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
  const answer = (choice: 'cancel' | 'move') => {
    setBusy(true)
    proposeLastMinute(choice).then(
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
