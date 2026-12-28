import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { getFeedback, getNote, getPlanState, getRun, getWorkout, postFeedbackRelaunch, postFeedbackStop, putNote } from '../api'
import type { FeedbackOut, RunDetailOut, WorkoutOut, WorkoutSummary } from '../api'
import App from '../App'
import { answered, planState, refused, serve } from '../test/api'
import { POLL_MS } from './FeedbackPanel'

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
  can_cancel: false,
  cancel_reason: null,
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
        active: { plan_id: 'p1', target_day: '2027-01-31', days_to_goal: 33, today: done, next: null, week_done: 0, week_total: 0 },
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

const feedback = (changes: Partial<FeedbackOut> = {}): FeedbackOut => ({
  status: 'ready',
  strength: 'Tu as tenu 4:04 /km sur le premier kilomètre.',
  improvement: 'Le dernier est parti trop vite : garde la cible.',
  consequence: 'Jeudi, le seuil profitera de cette régularité.',
  failure_cause: null,
  can_relaunch: false,
  ...changes,
})

afterEach(() => vi.useRealTimers())

test('the analysis shows above the data, then its three parts', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  vi.mocked(getRun).mockResolvedValue(answered(run()))
  vi.mocked(getFeedback).mockResolvedValue(answered(feedback({ status: 'generating', strength: null, improvement: null, consequence: null })))
  await openDone()

  expect(await screen.findByText('Analyse en cours…')).toBeDefined()
  expect(screen.getByText('Bloc par Bloc')).toBeDefined() // the data stay readable

  vi.mocked(getFeedback).mockResolvedValue(answered(feedback()))
  // The poll starts once the first answer is in: step until the next one shows.
  await vi.waitFor(async () => {
    await act(() => vi.advanceTimersByTimeAsync(POLL_MS))
    expect(screen.getByText('Point fort')).toBeDefined()
  })
  expect(screen.getByText(/Jeudi, le seuil/)).toBeDefined()
})

test('an analysis error offers Relancer and Arrêter l’analyse', async () => {
  vi.mocked(getRun).mockResolvedValue(answered(run()))
  const failed = feedback({ status: 'failed', failure_cause: 'technical', can_relaunch: true, strength: null, improvement: null, consequence: null })
  vi.mocked(getFeedback).mockResolvedValue(answered(failed))
  await openDone()

  expect(await screen.findByText(/Erreur d’analyse/)).toBeDefined()
  vi.mocked(postFeedbackRelaunch).mockResolvedValue(answered(feedback({ status: 'generating' })))
  fireEvent.click(screen.getByRole('button', { name: 'Relancer' }))
  expect(postFeedbackRelaunch).toHaveBeenCalledWith(expect.objectContaining({ path: { icu_activity_id: 'i70' } }))
  expect(await screen.findByText('Analyse en cours…')).toBeDefined()
})

test('without relaunch left, only Arrêter l’analyse, then avis indisponible', async () => {
  vi.mocked(getRun).mockResolvedValue(answered(run()))
  const failed = feedback({ status: 'failed', failure_cause: 'rejected', can_relaunch: false, strength: null, improvement: null, consequence: null })
  vi.mocked(getFeedback).mockResolvedValue(answered(failed))
  await openDone()

  expect(await screen.findByText(/Avis indisponible/)).toBeDefined()
  expect(screen.queryByRole('button', { name: 'Relancer' })).toBeNull()
  vi.mocked(postFeedbackStop).mockResolvedValue(answered({ ...failed, status: 'stopped' }))
  fireEvent.click(screen.getByRole('button', { name: 'Arrêter l’analyse' }))
  expect(postFeedbackStop).toHaveBeenCalled()
})

test('a note is saved when the field is left; a failure keeps the text to retry', async () => {
  vi.mocked(getRun).mockResolvedValue(answered(run()))
  vi.mocked(getFeedback).mockResolvedValue(answered(feedback()))
  vi.mocked(getNote).mockResolvedValue(answered({ text: '' }))
  await openDone()

  const field = await screen.findByLabelText('Ce que les chiffres ne disent pas')
  vi.mocked(putNote).mockResolvedValue({ data: undefined, error: { code: 'UNKNOWN' } } as never)
  fireEvent.change(field, { target: { value: 'Jambes lourdes au 3e km' } })
  fireEvent.blur(field)
  expect(await screen.findByText(/Note non enregistrée/)).toBeDefined()
  expect((field as HTMLTextAreaElement).value).toBe('Jambes lourdes au 3e km')

  vi.mocked(putNote).mockResolvedValue(answered({ text: 'Jambes lourdes au 3e km' }))
  fireEvent.click(screen.getByRole('button', { name: 'Réessayer' }))
  expect(await screen.findByText('Note enregistrée.')).toBeDefined()
  expect(putNote).toHaveBeenLastCalledWith(
    expect.objectContaining({ path: { icu_activity_id: 'i70' }, body: { text: 'Jambes lourdes au 3e km' } }),
  )
})
