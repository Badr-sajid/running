// Answers of the mocked API client for the screen tests (synthetic data only).
import { vi } from 'vitest'
import * as api from '../api'
import type { HistoryImportOut, PlanStateOut, ProfileOut, PublicationOut, SyncStatusOut, ThresholdOut } from '../api'

export const answered = (data: unknown) => ({ data, error: undefined }) as never
export const refused = (code: string, detail?: string) => ({ data: undefined, error: { code, detail } }) as never

export const importStatus = (changes: Partial<HistoryImportOut> = {}): HistoryImportOut => ({
  status: 'running',
  batches_done: 3,
  batches_total: 14,
  ready: false,
  error_code: null,
  active_job_id: 4,
  ...changes,
})

export const profile = (changes: Partial<ProfileOut> = {}): ProfileOut => ({
  validated: false,
  profile: null,
  records: {
    basis: 'gap',
    covers_since: '2025-11-22',
    efforts: [
      { distance_m: 5000, time_s: 1204, day: '2026-11-11' },
      { distance_m: 21097, time_s: 6240, day: '2026-09-20' },
    ],
  },
  resting_hr: { latest: 49, latest_day: '2026-12-26', before: 52 },
  sleep_s: { latest: 25920, latest_day: '2026-12-26', before: null },
  ctl: { latest: 41.6, latest_day: '2026-12-27', before: 38.2 },
  hr_zones: { bounds: [119, 149, 160, 184, 194], imported_count: 5, too_few: false },
  threshold_in_force: null,
  threshold_proposal: {
    s_per_km: 265,
    reason: 'Vitesse critique sur 4 distances des 16 dernières semaines (1 mile, 3 km, 5 km, 10 km).',
  },
  threshold_min_s_per_km: 150,
  threshold_max_s_per_km: 600,
  trend_days: 28,
  fatigue: {
    observation_only: true,
    signals: [
      { name: 'resting_hr', days: 12, needed: 28, ready: false, mean: null, recent: null, gap: null },
      { name: 'sleep', days: 0, needed: 28, ready: false, mean: null, recent: null, gap: null },
    ],
    episodes: [],
  },
  ...changes,
})

export const validated = (): ProfileOut =>
  profile({
    validated: true,
    threshold_proposal: null,
    threshold_in_force: { s_per_km: 265, effective_from: '2026-12-27' },
    profile: {
      injuries_current: '',
      injuries_past: 'Périostite 2024',
      available_days: ['tue', 'thu', 'sun'],
      long_run_day: 'sun',
      unavailabilities: [{ start_on: '2027-01-10', end_on: '2027-01-17', note: 'Ski' }],
      timezone: 'Europe/Paris',
    },
  })

export const threshold = (): ThresholdOut => ({
  in_force: { s_per_km: 265, effective_from: '2026-12-27' },
  history: [{ s_per_km: 265, effective_from: '2026-12-27', reason: 'Estimé à la création du profil', origin: 'initial' }],
  min_s_per_km: 150,
  max_s_per_km: 600,
})

export const syncStatus = (changes: Partial<SyncStatusOut> = {}): SyncStatusOut => ({
  reception_ok: true,
  reception_code: null,
  last_sync_at: '2026-12-27T19:03:10Z',
  last_run: { started_at: '2026-12-27T08:00:01', distance_m: 7000, moving_time_s: 2238, figures_hidden: false },
  active_job_id: null,
  backup: { state: 'ok', last_success_at: '2026-12-27T01:31:00Z', cause: null },
  ...changes,
})

// Every endpoint answers something sensible for an athlete at the given step.
export function serve(onboarding: 'welcome' | 'import' | 'done', first_name: string | null = 'Badr') {
  vi.mocked(api.getMe).mockResolvedValue(answered({ first_name, onboarding }))
  vi.mocked(api.getHistoryImport).mockResolvedValue(answered(importStatus({ status: 'not_started', batches_total: 0, batches_done: 0, active_job_id: null })))
  vi.mocked(api.getRunnerProfile).mockResolvedValue(answered(onboarding === 'done' ? validated() : profile()))
  vi.mocked(api.getPaceThreshold).mockResolvedValue(answered(threshold()))
  vi.mocked(api.getSyncStatus).mockResolvedValue(answered(syncStatus()))
  vi.mocked(api.postSync).mockResolvedValue(answered({ job_id: 7 }))
  vi.mocked(api.getJob).mockResolvedValue(answered({ job_id: 7, kind: 'sync', status: 'succeeded', steps_done: 2, steps_total: 2, step: null, error_code: null }))
  vi.mocked(api.getPlanState).mockResolvedValue(answered(planState()))
  vi.mocked(api.getPublication).mockResolvedValue(answered(publication()))
  vi.mocked(api.getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [] }))
  vi.mocked(api.getRuns).mockResolvedValue(answered({ last_feedback: null, runs: [] }))
  vi.mocked(api.getNote).mockResolvedValue(answered({ text: '' }))
  vi.mocked(api.getAiCost).mockResolvedValue(answered({ month_eur: 0.43, budget_eur: 10, alert: false, calls: 2 }))
  vi.mocked(api.getGoalForm).mockResolvedValue(
    answered({ profile_validated: onboarding === 'done', first_possible_day: '2027-01-24', available_days: ['tue', 'thu', 'sun'], long_run_day: 'sun' }),
  )
}

export const planState = (changes: Partial<PlanStateOut> = {}): PlanStateOut => ({
  card: 'none',
  generating: null,
  failed: null,
  proposed_plan_id: null,
  active: null,
  stopped_plan_id: null,
  stopped_finished: false,
  goal_id: null,
  ...changes,
})

export const publication = (changes: Partial<PublicationOut> = {}): PublicationOut => ({
  ok: null,
  code: 'PUBLICATION_DISABLED',
  disabled: true,
  last_published_at: null,
  last_published_workout: null,
  pending: 0,
  hr_zones_changed: false,
  ...changes,
})
