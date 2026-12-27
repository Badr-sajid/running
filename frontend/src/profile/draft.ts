import type { ProfileFields } from '../data/api'
import type { Day } from '../days'

// What the athlete types in the profile form, before it is sent.
export type Period = { start: string; end: string; note: string }
export type Draft = {
  injuriesCurrent: string
  injuriesPast: string
  days: Day[]
  longRun: Day | null
  periods: Period[]
}

export const timezone = () => Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'

export function draftFrom(fields: ProfileFields | null | undefined): Draft {
  if (!fields) return { injuriesCurrent: '', injuriesPast: '', days: [], longRun: null, periods: [] }
  return {
    injuriesCurrent: fields.injuries_current ?? '',
    injuriesPast: fields.injuries_past ?? '',
    days: fields.available_days,
    longRun: fields.long_run_day,
    periods: (fields.unavailabilities ?? []).map((u) => ({ start: u.start_on, end: u.end_on, note: u.note ?? '' })),
  }
}

// Why the draft cannot be sent yet, or undefined (UX-DR7: the reason above the button).
export function draftProblem(draft: Draft): string | undefined {
  if (draft.days.length === 0) return 'Choisis au moins un jour disponible.'
  if (!draft.longRun) return 'Choisis le jour de ta sortie longue.'
  for (const period of draft.periods) {
    if (!period.start || !period.end) return 'Indique le début et la fin de chaque indisponibilité.'
    if (period.end < period.start) return 'Une période d’indisponibilité finit avant de commencer.'
  }
  return undefined
}

export function fieldsFrom(draft: Draft): ProfileFields {
  return {
    injuries_current: draft.injuriesCurrent.trim(),
    injuries_past: draft.injuriesPast.trim(),
    available_days: draft.days,
    long_run_day: draft.longRun ?? 'sun',
    unavailabilities: draft.periods.map((p) => ({ start_on: p.start, end_on: p.end, note: p.note.trim() })),
    timezone: timezone(),
  }
}
