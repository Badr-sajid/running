import {
  getHistoryImport,
  getJob,
  getMe,
  getPaceThreshold,
  getRunnerProfile,
  getSyncStatus,
  postHistoryImport,
  postPaceThresholdCorrection,
  postSync,
  putRunnerProfile,
  putRunnerProfileDetails,
  type HistoryImportOut,
  type JobOut,
  type Me,
  type ProfileFields,
  type ProfileOut,
  type SyncStatusOut,
  type ThresholdOut,
} from '../api'
import { send } from './http'

export type { HistoryImportOut, JobOut, Me, ProfileFields, ProfileOut, SyncStatusOut, ThresholdOut }

export const readMe = () => send((signal) => getMe({ signal }))
export const readImport = () => send((signal) => getHistoryImport({ signal }))
export const startImport = () => send((signal) => postHistoryImport({ signal }))
export const readProfile = () => send((signal) => getRunnerProfile({ signal }))
export const readThreshold = () => send((signal) => getPaceThreshold({ signal }))
export const readSyncStatus = () => send((signal) => getSyncStatus({ signal }))
export const requestSync = () => send((signal) => postSync({ signal }))
export const readJob = (jobId: number) => send((signal) => getJob({ path: { job_id: jobId }, signal }))

export const validateProfile = (fields: ProfileFields, thresholdSPerKm: number) =>
  send((signal) =>
    putRunnerProfile({ body: { ...fields, threshold_s_per_km: thresholdSPerKm }, signal }),
  )

export const saveProfileDetails = (fields: ProfileFields) =>
  send((signal) => putRunnerProfileDetails({ body: fields, signal }))

export const correctThreshold = (sPerKm: number) =>
  send((signal) => postPaceThresholdCorrection({ body: { s_per_km: sPerKm }, signal }))

export const percent = (h: HistoryImportOut) =>
  h.batches_total ? Math.floor((100 * h.batches_done) / h.batches_total) : 0
