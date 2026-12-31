import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../data/http'
import { offlineReason, useConnection } from '../data/connection'
import { askAiEdit, freshProposal, readAiEditJob, type ProposalOut } from '../data/proposals'
import PrimaryButton from '../ui/PrimaryButton'
import SecondaryButton from '../ui/SecondaryButton'
import TextArea from '../ui/TextArea'
import ProposalSheet from './ProposalSheet'

type Props = { onClose: (message: string | null) => void; initial?: string }
type Phase = 'write' | 'waiting' | 'said' | 'failed'

const POLL_MS = 1000
const GIVE_UP_MS = 120_000

// Out of scope or refused: a text of its own says where to go; nothing changed.
const AI_EDIT_ANSWERS: Record<string, string> = {
  SCOPE_MULTIPLE_WEEKS: 'Je ne change qu’une semaine à la fois : fais une demande par semaine.',
  SCOPE_ADD: 'Je n’ajoute pas de Séance : demande plutôt plus de volume sur une Séance de la semaine.',
  SCOPE_REMOVE: 'Pour retirer une Séance, ouvre-la et touche « Annuler la séance ».',
  SCOPE_GOAL: 'Pour changer d’Objectif, passe par Plan › Nouvel Objectif.',
  SCOPE_AMBIGUOUS: 'Je n’ai pas compris quoi changer. Précise la semaine, par exemple « réduis la semaine 6 ».',
  GUARD_RUN_CAP:
    'Le plafond de sortie (115 % de ta plus longue course des 30 jours) bloque cette demande. Tu peux « Modifier à la main » la Séance.',
  GUARD_LIGHTENED:
    'Cette Séance vient d’être allégée pour récupérer : elle ne peut pas être augmentée pendant 7 jours. « Modifier à la main » donne la date.',
  GUARD_RECOVERY:
    'Tu es en Mode Reprise : pas encore d’allure de course. « Modifier à la main » donne la date à partir de laquelle elle revient.',
}

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

// « Demander un changement à l'IA » (story 6.7, FR22): one sentence, one week. Closed
// while waiting, the answer waits on the Accueil until the end of the day.
export default function AiEditSheet({ onClose, initial = '' }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  const open = useRef(true)
  const { reach } = useConnection()
  const [text, setText] = useState(initial)
  const [phase, setPhase] = useState<Phase>('write')
  const [said, setSaid] = useState<string | null>(null)
  const [proposal, setProposal] = useState<ProposalOut | null>(null)

  useEffect(() => {
    open.current = true
    const node = dialog.current
    if (node && !node.open) {
      if (typeof node.showModal === 'function') node.showModal()
      else node.setAttribute('open', '')
    }
    title.current?.focus()
    return () => {
      open.current = false
      node?.close?.()
    }
  }, [])

  const send = async () => {
    setPhase('waiting')
    setSaid(null)
    try {
      const { job_id } = await askAiEdit(text.trim())
      const until = Date.now() + GIVE_UP_MS
      while (open.current && Date.now() < until) {
        const job = await readAiEditJob(job_id)
        if (job.status === 'succeeded' || job.status === 'failed') {
          if (job.step?.startsWith('proposal:')) {
            const found = await freshProposal('ai_edit')
            if (found) return setProposal(found)
          }
          const answer = job.error_code ? AI_EDIT_ANSWERS[job.error_code] : undefined
          if (answer) {
            setSaid(answer)
            return setPhase('said')
          }
          return setPhase('failed')
        }
        await wait(POLL_MS)
      }
      if (open.current) setPhase('failed')
    } catch (error) {
      setSaid(error instanceof ApiError && error.detail ? error.detail : null)
      setPhase('failed')
    }
  }

  if (proposal)
    return (
      <ProposalSheet
        proposal={proposal}
        onDone={(message) => onClose(message)}
        onLater={() => onClose('Proposition en attente : retrouve-la sur l’Accueil jusqu’à minuit.')}
      />
    )
  return (
    <dialog ref={dialog} className="sheet" aria-labelledby="ai-edit-title" onCancel={() => onClose(null)}>
      <h2 id="ai-edit-title" ref={title} tabIndex={-1} className="title-md">
        Demander un changement
      </h2>
      {phase === 'waiting' ? (
        <p className="body" role="status">
          Je regarde ta semaine…
        </p>
      ) : (
        <TextArea
          label="Ce que tu veux changer"
          help="Une semaine à la fois, par exemple « réduis la semaine 6 »."
          value={text}
          maxLength={500}
          onChange={setText}
        />
      )}
      {phase === 'said' && (
        <p className="body" role="note">
          {said}
        </p>
      )}
      {phase === 'failed' && (
        <p className="field__error" role="alert">
          {said ?? 'L’IA ne répond pas pour l’instant. Ta demande est gardée.'}
        </p>
      )}
      {phase !== 'waiting' && (
        <PrimaryButton onPress={() => void send()} disabledReason={text.trim() ? offlineReason(reach) : 'Écris ta demande.'}>
          {phase === 'failed' ? 'Réessayer' : 'Envoyer'}
        </PrimaryButton>
      )}
      <SecondaryButton onPress={() => onClose(null)}>Fermer</SecondaryButton>
    </dialog>
  )
}
