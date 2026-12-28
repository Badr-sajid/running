import {
  getLastMinute,
  getPendingActions,
  postConfirmation,
  postLastMinute,
  postLater,
  postProposalRefusal,
  type LastMinuteOut,
  type PendingProposalOut as ProposalOut,
} from '../api'
import { send } from './http'

export type { LastMinuteOut, ProposalOut }

// « Empêchement › Dernière minute » (story 6.3): the Séance named, then a proposal.
export const readLastMinute = () => send((signal) => getLastMinute({ signal }))
export const proposeLastMinute = (choice: 'cancel' | 'move') =>
  send((signal) => postLastMinute({ body: { choice }, signal }))

// A proposal (stories 6.3, 6.4): confirmed with the digest of the effect shown.
const path = (id: string) => ({ path: { proposal_id: id } })
export const confirmProposal = (p: ProposalOut) =>
  send((signal) => postConfirmation({ ...path(p.id), body: { digest: p.digest }, signal }))
export const refuseProposal = (id: string) => send((signal) => postProposalRefusal({ ...path(id), signal }))
export const laterProposal = (id: string) => send((signal) => postLater({ ...path(id), signal }))
// Read again after PROPOSAL_STALE: the same kind, recomputed on the Plan as it is.
export const freshProposal = async (kind: ProposalOut['kind']) => {
  const pending = await send((signal) => getPendingActions({ signal }))
  return pending.proposals.find((p) => p.kind === kind) ?? null
}
