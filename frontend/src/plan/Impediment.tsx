import { useId, useState } from 'react'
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
import { fullDay, todayIso } from '../format'
import SecondaryButton from '../ui/SecondaryButton'
import Sheet from '../ui/Sheet'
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
        setStep('closed') // one sheet at a time: the proposal takes its place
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
  const shut = () => setStep('closed')
  const back = () => setStep('menu')
  const note = message && (
    <p className="banner banner--warning" role="alert">
      {message}
    </p>
  )
  return (
    <>
      {message && step === 'closed' && (
        <p className="meta" role="status">
          {message}
        </p>
      )}
      <SecondaryButton onPress={() => setStep('menu')}>Empêchement</SecondaryButton>
      {step === 'menu' && (
        <Sheet title="Qu’est-ce qui t’empêche ?" onClose={shut}>
          <ul className="list">
            <Choice label="Dernière minute" sub="Annuler ou déplacer la séance" onPress={lastMinute} busy={busy} />
            <Choice label="Malade" sub="Adapter les prochains jours" onPress={sickQuestion} busy={busy} />
            <Choice label="Blessé" sub="Adapter ou mettre le plan en pause" onPress={injuryQuestion} busy={busy} />
          </ul>
          <SecondaryButton onPress={shut}>Annuler</SecondaryButton>
          {note}
        </Sheet>
      )}
      {step === 'question' && (
        <Sheet
          title={w ? `${w.name} ${w.day === todayIso() ? 'd’aujourd’hui' : `du ${fullDay(w.day)}`} : annuler ou déplacer ?` : 'Dernière minute'}
          onClose={shut}
          onBack={back}
        >
          {w ? (
            <>
              <SecondaryButton onPress={() => answer('cancel')} busy={busy} disabledReason={offlineReason(reach)}>
                Annuler
              </SecondaryButton>
              <SecondaryButton onPress={() => answer('move')} busy={busy}>
                Déplacer
              </SecondaryButton>
            </>
          ) : (
            <p className="body">{target?.none_reason}</p>
          )}
          {note}
        </Sheet>
      )}
      {step === 'sick' && sick && (
        <Sheet
          title="Fièvre ou symptômes sous le cou ?"
          subtitle="Toux grasse ou poitrine encombrée, courbatures généralisées, troubles digestifs."
          onClose={shut}
          onBack={back}
        >
          <p className="banner banner--warning" role="note">
            <span aria-hidden="true">⚠️ </span>
            {sick.alarm_signs}
          </p>
          <SecondaryButton onPress={() => declare(true, null)} busy={busy} disabledReason={offlineReason(reach)}>
            Oui
          </SecondaryButton>
          <SecondaryButton onPress={() => declare(false, null)} busy={busy}>
            Non
          </SecondaryButton>
          {note}
        </Sheet>
      )}
      {step === 'sick-today' && sick?.today && (
        <Sheet title={`${sick.today.name} d’aujourd’hui : la raccourcir ou l’annuler ?`} onClose={shut} onBack={() => setStep('sick')}>
          <p className="sheet__subtitle">Raccourcie d’un tiers, en footing.</p>
          <SecondaryButton onPress={() => declare(false, 'shorten')} busy={busy} disabledReason={offlineReason(reach)}>
            La raccourcir
          </SecondaryButton>
          <SecondaryButton onPress={() => declare(false, 'cancel')} busy={busy}>
            L’annuler
          </SecondaryButton>
          {note}
        </Sheet>
      )}
      {step === 'injury' && injury && (
        <Sheet title="Comment est la douleur ?" onClose={shut} onBack={back}>
          <ul className="list">
            {injury.levels.map((level) => (
              <Choice key={level.value} label={level.label} sub={level.criteria} onPress={() => hurt(level.value)} busy={busy} />
            ))}
          </ul>
          <SecondaryButton onPress={shut}>Annuler</SecondaryButton>
          {note}
        </Sheet>
      )}
      {step === 'injury-other' && (
        <Sheet title="Suspendre ou annuler le plan ?" onClose={shut} onBack={() => setStep('injury')}>
          <SecondaryButton onPress={() => propose(() => proposeInjury('suspend'))} busy={busy} disabledReason={offlineReason(reach)}>
            Suspendre le plan
          </SecondaryButton>
          {onStop ? (
            <SecondaryButton
              onPress={() => {
                setStep('closed')
                onStop()
              }}
            >
              Annuler le plan
            </SecondaryButton>
          ) : (
            <p className="meta">Pour l’annuler : Plan actuel › Arrêter le plan.</p>
          )}
          {note}
        </Sheet>
      )}
      {proposal && (
        <ProposalSheet
          proposal={proposal}
          onDone={(said) => close(said)}
          onLater={() => close('Proposition en attente : retrouve-la sur l’Accueil jusqu’à minuit.')}
        />
      )}
    </>
  )
}

function Choice({ label, sub, onPress, busy }: { label: string; sub: string; onPress: () => void; busy?: boolean }) {
  const subId = useId()
  return (
    <li>
      <button
        type="button"
        className="choice-row"
        aria-label={label}
        aria-describedby={subId}
        aria-disabled={busy ? 'true' : undefined}
        onClick={() => !busy && onPress()}
      >
        <span className="choice-row__text">
          <span>{label}</span>
          <span id={subId} className="choice-row__sub">
            {sub}
          </span>
        </span>
        <span className="choice-row__chevron" aria-hidden="true">
          ›
        </span>
      </button>
    </li>
  )
}
