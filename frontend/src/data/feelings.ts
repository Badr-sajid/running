import { getPendingActions, postFeeling, type FeelingOut, type PendingActionsOut, type PendingFeelingOut } from '../api'
import { send } from './http'

export type { FeelingOut, PendingActionsOut, PendingFeelingOut }
export type FeelingValue = FeelingOut['value']

export const readPendingActions = () => send((signal) => getPendingActions({ signal }))
export const sendFeeling = (icuActivityId: string, value: FeelingValue) =>
  send((signal) => postFeeling({ body: { icu_activity_id: icuActivityId, value }, signal }))
