import {
  getPendingActions,
  getRun,
  postAttachmentAnswer,
  postFeeling,
  type FeelingOut,
  type PendingActionsOut,
  type PendingAttachmentOut,
  type PendingFeelingOut,
  type RunDetailOut,
} from '../api'
import { ApiError, send } from './http'

export type { FeelingOut, PendingActionsOut, PendingAttachmentOut, PendingFeelingOut, RunDetailOut }
export type FeelingValue = FeelingOut['value']

export const readPendingActions = () => send((signal) => getPendingActions({ signal }))
export const sendFeeling = (icuActivityId: string, value: FeelingValue) =>
  send((signal) => postFeeling({ body: { icu_activity_id: icuActivityId, value }, signal }))
export const answerAttachment = (icuActivityId: string, yes: boolean) =>
  send((signal) => postAttachmentAnswer({ path: { icu_activity_id: icuActivityId }, body: { yes }, signal }))

// The run screen (stories 4.4 to 4.6): before its Ressenti the API answers 409
// FEELING_REQUIRED, read here as « waiting » rather than as a failure (AD-23).
// `run` null: the run waits for its Ressenti.
export type RunScreen = { run: RunDetailOut | null }
export const readRun = async (icuActivityId: string): Promise<RunScreen> => {
  try {
    const run = await send((signal) => getRun({ path: { icu_activity_id: icuActivityId }, signal }))
    return { run }
  } catch (error) {
    if (error instanceof ApiError && error.code === 'FEELING_REQUIRED') return { run: null }
    throw error
  }
}
