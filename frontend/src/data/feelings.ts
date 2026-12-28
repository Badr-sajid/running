import {
  getPendingActions,
  postAttachmentAnswer,
  postFeeling,
  type FeelingOut,
  type PendingActionsOut,
  type PendingAttachmentOut,
  type PendingFeelingOut,
} from '../api'
import { send } from './http'

export type { FeelingOut, PendingActionsOut, PendingAttachmentOut, PendingFeelingOut }
export type FeelingValue = FeelingOut['value']

export const readPendingActions = () => send((signal) => getPendingActions({ signal }))
export const sendFeeling = (icuActivityId: string, value: FeelingValue) =>
  send((signal) => postFeeling({ body: { icu_activity_id: icuActivityId, value }, signal }))
export const answerAttachment = (icuActivityId: string, yes: boolean) =>
  send((signal) => postAttachmentAnswer({ path: { icu_activity_id: icuActivityId }, body: { yes }, signal }))
