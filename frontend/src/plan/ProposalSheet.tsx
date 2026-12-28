import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../data/http'
import { offlineReason, useConnection } from '../data/connection'
import { confirmProposal, freshProposal, laterProposal, refuseProposal, reviseFromAdvice, type ProposalOut } from '../data/proposals'
import { useNavigation } from '../shell/navigation'
import { fullDay, km, pace } from '../format'
import Spoken from '../ui/Spoken'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'

type Props = {
  proposal: ProposalOut
  // A message for the screen that opened it: « Plan modifié », « Rien n'a changé ».
  onDone: (message: string) => void
  onLater: () => void
}

function Change({ change }: { change: ProposalOut['changes'][number] }) {
  const before = `${change.name} · ${fullDay(change.day)} · ${km(change.distance_m)}`
  const after =
    change.after_day === null
      ? 'Annulée'
      : `${change.after_name ?? change.name} · ${fullDay(change.after_day)} · ${km(change.after_distance_m ?? change.distance_m)}`
  return (
    <li className="proposal-change">
      <span className="list-row__sub">Avant : {before}</span>
      <span className="list-row__label">Après : {after}</span>
    </li>
  )
}

// A proposal (FR19, UX-DR26): its why and the Séances touched, before and after,
// then « Confirmer », « Refuser » or « Décider plus tard ». Nothing changes before
// « Confirmer »; a Plan changed since shows the new proposal first (AD-4).
export default function ProposalSheet({ proposal, onDone, onLater }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const { reach } = useConnection()
  const [shown, setShown] = useState(proposal)
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<string | null>(null)
  const { push } = useNavigation()
  // The advice to revise the Plan (story 7.9, UX-DR27): « Revoir le plan » or
  // « Fermer »; a swipe or a tap on the veil closes it too.
  const advice = shown.kind === 'plan_revision'

  useEffect(() => {
    const node = dialog.current
    if (node && !node.open) {
      if (typeof node.showModal === 'function') node.showModal()
      else node.setAttribute('open', '')
    }
    title.current?.focus()
    return () => node?.close?.()
  }, [])

  const failed = (error: unknown) => {
    setBusy(false)
    if (error instanceof ApiError && error.code === 'PROPOSAL_EXPIRED') onDone(error.detail ?? 'Trop tard : rien n’a changé.')
    else if (error instanceof ApiError && error.network) setNote('Pas de réseau : rien n’a changé.')
    else setNote(error instanceof ApiError && error.detail ? error.detail : 'L’envoi a échoué. Réessaie.')
  }
  const confirm = () => {
    setBusy(true)
    setNote(null)
    confirmProposal(shown).then(
      () => onDone('C’est fait : ton Plan est modifié et part sur ta montre.'),
      async (error: unknown) => {
        if (error instanceof ApiError && error.code === 'PROPOSAL_STALE') {
          const fresh = await freshProposal(shown.kind).catch(() => null)
          setBusy(false)
          if (fresh) {
            setShown(fresh)
            setNote('Ton Plan a changé : voici la proposition mise à jour.')
          } else onDone(error.detail ?? 'Cette proposition ne tient plus.')
        } else failed(error)
      },
    )
  }
  const refuse = () => {
    setBusy(true)
    refuseProposal(shown.id).then(() => onDone('Rien n’a changé.'), failed)
  }
  const revise = () => {
    setBusy(true)
    setNote(null)
    reviseFromAdvice(shown.id).then((started) => {
      onDone('Révision demandée : ton Plan continue en attendant.')
      push(started.status === 'proposed' ? `plan-view:${started.plan_id}` : `generating:${started.plan_id}`)
    }, failed)
  }
  const close = () => {
    refuseProposal(shown.id).then(
      () => onDone('Ton Plan ne change pas.'),
      () => onDone('Ton Plan ne change pas.'),
    )
  }
  const later = () => {
    laterProposal(shown.id).then(onLater, onLater)
  }
  // A protocol with nothing to change still starts with « Confirmer » (story 6.5).
  // New paces change no Séance by name, but every pace (stories 7.8, 8.5).
  const paces = shown.threshold_from_s_per_km != null && shown.threshold_to_s_per_km != null
  const empty = shown.changes.length === 0 && !shown.ends_on && !paces
  return (
    <dialog
      ref={dialog}
      className="sheet"
      aria-labelledby="proposal-title"
      onCancel={(event) => {
        event.preventDefault()
        if (advice) close()
      }}
      onClick={(event) => {
        if (advice && event.target === dialog.current) close()
      }}
    >
      <h2 id="proposal-title" ref={title} tabIndex={-1} className="title-md">
        {shown.subject}
      </h2>
      <p className="body">{shown.why}</p>
      {shown.ends_on && <p className="meta">Jusqu’au {fullDay(shown.ends_on)}.</p>}
      {paces && (
        <p className="body">
          Seuil d’allure : <Spoken said={pace(shown.threshold_from_s_per_km!)} /> → <Spoken said={pace(shown.threshold_to_s_per_km!)} />
        </p>
      )}
      {shown.changes.length > 0 && (
        <ul className="list" aria-label="Séances touchées">
          {shown.changes.map((c) => (
            <Change key={c.workout_id} change={c} />
          ))}
        </ul>
      )}
      {shown.expires_on && <p className="caption">Valable jusqu’à ce soir minuit.</p>}
      {note && (
        <p role="alert" className="banner banner--warning">
          {note}
        </p>
      )}
      {advice ? (
        <>
          <PrimaryButton onPress={revise} busy={busy} disabledReason={offlineReason(reach)}>
            Revoir le plan
          </PrimaryButton>
          <SecondaryButton onPress={close}>Fermer</SecondaryButton>
        </>
      ) : (
        <>
          {!empty && (
            <PrimaryButton onPress={confirm} busy={busy} disabledReason={offlineReason(reach)}>
              Confirmer
            </PrimaryButton>
          )}
          <SecondaryButton onPress={refuse}>Refuser</SecondaryButton>
          <SecondaryButton onPress={later}>Décider plus tard</SecondaryButton>
        </>
      )}
    </dialog>
  )
}
