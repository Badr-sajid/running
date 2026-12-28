import {
  getLastMinute,
  getInjury,
  postInjury,
  getJob,
  getSick,
  getPendingActions,
  postAiEdit,
  postAdvisedRevision,
  postConfirmation,
  postLastMinute,
  postLater,
  postProposalRefusal,
  postSick,
  type LastMinuteOut,
  type SickOut,
  type PendingProposalOut as ProposalOut,
} from '../api'
import { send } from './http'

export type { LastMinuteOut, ProposalOut, SickOut }

// « Empêchement › Dernière minute » (story 6.3): the Séance named, then a proposal.
export const readLastMinute = () => send((signal) => getLastMinute({ signal }))
export const proposeLastMinute = (choice: 'cancel' | 'move') =>
  send((signal) => postLastMinute({ body: { choice }, signal }))

// « Malade » (story 6.5): the alarm signs first, then one or two questions.
export const readSick = () => send((signal) => getSick({ signal }))
export const proposeSick = (fever: boolean, todayChoice: 'shorten' | 'cancel' | null) =>
  send((signal) => postSick({ body: { fever, today_choice: todayChoice }, signal }))

// « Demander un changement à l'IA » (story 6.7): a job, then a proposal or a code.
export const readInjury = () => send((signal) => getInjury({ signal }))
export const proposeInjury = (severity: 'serious' | 'light' | 'suspend') =>
  send((signal) => postInjury({ body: { severity }, signal }))
export type { InjuryOut } from '../api'

export const askAiEdit = (instruction: string) => send((signal) => postAiEdit({ body: { instruction }, signal }))
export const readAiEditJob = (jobId: number) => send((signal) => getJob({ path: { job_id: jobId }, signal }))

// A proposal (stories 6.3, 6.4): confirmed with the digest of the effect shown.
const path = (id: string) => ({ path: { proposal_id: id } })
export const confirmProposal = (p: ProposalOut) =>
  send((signal) => postConfirmation({ ...path(p.id), body: { digest: p.digest }, signal }))
export const refuseProposal = (id: string) => send((signal) => postProposalRefusal({ ...path(id), signal }))
// « Revoir le plan » from the advice (story 7.9): a revision starts.
export const reviseFromAdvice = (id: string) => send((signal) => postAdvisedRevision({ ...path(id), signal }))
export const laterProposal = (id: string) => send((signal) => postLater({ ...path(id), signal }))
// Read again after PROPOSAL_STALE: the same kind, recomputed on the Plan as it is.
export const freshProposal = async (kind: ProposalOut['kind']) => {
  const pending = await send((signal) => getPendingActions({ signal }))
  return pending.proposals.find((p) => p.kind === kind) ?? null
}
