import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { getPendingActions, getSyncStatus, postFeeling } from '../api'
import App from '../App'
import { answered, serve, syncStatus } from '../test/api'
import { GUARD_MS } from './FeelingSheet'

const run = (id: string, startedAt: string, workoutName: string | null = 'Footing 8 km') => ({
  icu_activity_id: id,
  started_at: startedAt,
  workout_name: workoutName,
})

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => vi.useRealTimers())

async function sheetFor(...runs: ReturnType<typeof run>[]) {
  serve('done')
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: runs, attachments: [], proposals: [] }))
  render(<App />)
  return screen.findByRole('dialog', { name: 'Comment tu l’as sentie ?' })
}

const option = (name: string) => screen.getByRole('button', { name })

test('the sheet asks before any figure, and ignores the first half second', async () => {
  const sheet = await sheetFor(run('i50', '2026-12-29T18:30:00'))
  expect(sheet.textContent).toContain('Un seul choix, il ne pourra plus être modifié.')
  expect(sheet.textContent).toContain('Footing 8 km')
  // The Séance keeps its name (AD-23); no pace nor heart rate of the run.
  expect(sheet.textContent).not.toMatch(/\/km|bpm/)

  fireEvent.click(option('facile'))
  expect(postFeeling).not.toHaveBeenCalled()

  act(() => vi.advanceTimersByTime(GUARD_MS))
  vi.mocked(postFeeling).mockResolvedValue(answered({ icu_activity_id: 'i50', value: 'easy', recorded_at: '' }))
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [] }))
  fireEvent.click(option('facile'))

  expect(postFeeling).toHaveBeenCalledWith(expect.objectContaining({ body: { icu_activity_id: 'i50', value: 'easy' } }))
  await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
})

test('escape does not close the sheet', async () => {
  const sheet = await sheetFor(run('i50', '2026-12-29T18:30:00'))
  fireEvent(sheet, new Event('cancel', { cancelable: true }))
  expect(screen.getByRole('dialog', { name: 'Comment tu l’as sentie ?' })).toBeDefined()
})

test('a failed send offers Réessayer and Plus tard, figures still hidden', async () => {
  await sheetFor(run('i50', '2026-12-29T18:30:00', null))
  expect(screen.getByRole('dialog').textContent).toContain('Course libre')
  act(() => vi.advanceTimersByTime(GUARD_MS))
  vi.mocked(postFeeling).mockRejectedValue(new TypeError('offline'))

  fireEvent.click(option('dur'))

  expect((await screen.findByRole('alert')).textContent).toBe('Ton ressenti n’a pas pu être envoyé.')
  fireEvent.click(screen.getByRole('button', { name: 'Plus tard' }))
  await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
})

test('one sheet per run, the oldest first', async () => {
  const sheet = await sheetFor(run('old', '2026-12-28T07:00:00', 'Sortie longue 14 km'), run('new', '2026-12-29T18:30:00'))
  expect(sheet.textContent).toContain('Sortie longue 14 km')
  act(() => vi.advanceTimersByTime(GUARD_MS))
  vi.mocked(postFeeling).mockResolvedValue(answered({ icu_activity_id: 'old', value: 'normal', recorded_at: '' }))
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [run('new', '2026-12-29T18:30:00')], attachments: [], proposals: [] }))

  fireEvent.click(option('normal'))

  await vi.waitFor(() => expect(screen.getByRole('dialog').textContent).toContain('Footing 8 km'))
})

test('the Synchro screen says « Ressenti à donner » instead of the figures', async () => {
  serve('done')
  vi.mocked(getSyncStatus).mockResolvedValue(
    answered(
      syncStatus({
        last_run: { started_at: '2026-12-27T08:00:01', distance_m: null, moving_time_s: null, figures_hidden: true },
      }),
    ),
  )
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: /Synchro/ }))
  expect(await screen.findByText(/Ressenti à donner/)).toBeDefined()
  expect(screen.queryByText(/7,0 km/)).toBeNull()
})
