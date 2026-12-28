import { fireEvent, render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { getPlanState, getRun, getWorkout } from '../api'
import type { RunDetailOut, WorkoutOut, WorkoutSummary } from '../api'
import App from '../App'
import { answered, planState, refused, serve } from '../test/api'

const done: WorkoutSummary = {
  id: 'w1',
  day: '2026-12-29',
  kind: 'interval',
  name: 'Fractionné 5 × 1 km',
  purpose: 'Travailler la VMA.',
  intensity_ref: 'I',
  distance_m: 9000,
  duration_s: 2700,
  status: 'done',
}

const detail: WorkoutOut = {
  ...done,
  plan_id: 'p1',
  sensations: 'Dur mais tenable.',
  justification: null,
  is_today: true,
  is_past: false,
  run_id: 'i70',
  blocks: [],
}

const run = (changes: Partial<RunDetailOut> = {}): RunDetailOut => ({
  icu_activity_id: 'i70',
  started_at: '2026-12-29T18:00:00',
  workout_id: 'w1',
  workout_name: done.name,
  session_type: 'interval',
  compliance_status: 'evaluated',
  score_pct: 50,
  respected: false,
  blocks: [
    { index: 0, kind: 'active', verdict: 'respected', basis: 'gap', measured: 244, low: 240, high: 250, drift: false },
    { index: 1, kind: 'recovery', verdict: 'not_judged', basis: 'hr', measured: null, low: 0, high: 130, drift: false },
    { index: 2, kind: 'active', verdict: 'off_target', basis: 'gap', measured: 262, low: 240, high: 250, drift: false },
  ],
  global_reason: null,
  temperature_c: null,
  raw_pace: false,
  figures: [
    { kind: 'pace_vs_target', value: 253, low: 240, high: 250 },
    { kind: 'distance', value: 9000, low: null, high: null },
    { kind: 'average_hr', value: 172, low: null, high: null },
  ],
  state: { feeling: 'hard', respected: false, label: 'fatigue probable' },
  intervals_url: 'https://intervals.icu/activities/i70',
  ...changes,
})

async function openDone() {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(
    answered(
      planState({
        card: 'active',
        active: { plan_id: 'p1', target_day: '2027-01-31', days_to_goal: 33, today: done, next: null },
      }),
    ),
  )
  vi.mocked(getWorkout).mockResolvedValue(answered(detail))
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Voir la séance' }))
}

test('each Bloc says its verdict in words, then the figures and the State of the day', async () => {
  vi.mocked(getRun).mockResolvedValue(answered(run()))
  await openDone()

  expect(await screen.findByText('fatigue probable')).toBeDefined()
  expect(screen.getByText('respecté')).toBeDefined()
  expect(screen.getByText('hors cible')).toBeDefined()
  expect(screen.getByText('non jugé')).toBeDefined()
  expect(screen.getByText('Température non disponible')).toBeDefined()
  expect(screen.getByText('Allure des Blocs rapides')).toBeDefined()
  expect(screen.getByText('9 km')).toBeDefined()
  const link = screen.getByRole('link', { name: 'Voir dans intervals.icu' })
  expect(link.getAttribute('href')).toBe('https://intervals.icu/activities/i70')
  expect(screen.queryByText(/Ouvre HealthFit/)).toBeNull()
})

test('laps off the Blocs give the global analysis and the feeling alone', async () => {
  vi.mocked(getRun).mockResolvedValue(
    answered(
      run({
        compliance_status: 'not_evaluable',
        score_pct: null,
        respected: null,
        blocks: [],
        global_reason: 'Les tours de la montre ne suivent pas les Blocs : analyse globale de la course.',
        temperature_c: 4.5,
        raw_pace: true,
        state: { feeling: 'hard', respected: null, label: 'dur · non comparé au plan' },
      }),
    ),
  )
  await openDone()

  expect(await screen.findByText('dur · non comparé au plan')).toBeDefined()
  expect(screen.getByText(/analyse globale de la course/)).toBeDefined()
  expect(screen.getByText(/4,5 °C/)).toBeDefined()
  expect(screen.getByText(/allure brute/)).toBeDefined()
})

test('before the Ressenti no figure shows', async () => {
  vi.mocked(getRun).mockResolvedValue(refused('FEELING_REQUIRED'))
  await openDone()

  expect(await screen.findByText(/Donne d’abord ton Ressenti/)).toBeDefined()
  expect(screen.queryByText('Tes données')).toBeNull()
})
