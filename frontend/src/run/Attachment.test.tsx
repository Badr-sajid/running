import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { getPendingActions, postAttachmentAnswer } from '../api'
import App from '../App'
import { answered, serve } from '../test/api'
import { GUARD_MS } from './FeelingSheet'

const question = (reason: 'day_before' | 'day_after' | 'short') => ({
  icu_activity_id: 'i60',
  started_at: '2026-12-30T18:00:00',
  workout_id: 'w1',
  workout_name: 'Footing 8 km',
  workout_day: '2026-12-29',
  reason,
})

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => vi.useRealTimers())

test('the question names the day of the Séance, then the Ressenti follows', async () => {
  serve('done')
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [question('day_before')], proposals: [] }))
  render(<App />)

  const sheet = await screen.findByRole('dialog', { name: 'C’est ta séance de mardi ?' })
  expect(sheet.textContent).toContain('Footing 8 km')
  fireEvent(sheet, new Event('cancel', { cancelable: true }))
  expect(screen.getByRole('dialog')).toBeDefined()

  act(() => vi.advanceTimersByTime(GUARD_MS))
  vi.mocked(postAttachmentAnswer).mockResolvedValue(answered({ icu_activity_id: 'i60', status: 'confirmed', workout_id: 'w1' }))
  vi.mocked(getPendingActions).mockResolvedValue(
    answered({
      feelings: [{ icu_activity_id: 'i60', started_at: '2026-12-30T18:00:00', workout_name: 'Footing 8 km' }],
      attachments: [],
      proposals: [],
    }),
  )
  fireEvent.click(screen.getByRole('button', { name: 'Oui, c’est elle' }))

  expect(postAttachmentAnswer).toHaveBeenCalledWith(
    expect.objectContaining({ path: { icu_activity_id: 'i60' }, body: { yes: true } }),
  )
  expect(await screen.findByRole('dialog', { name: 'Comment tu l’as sentie ?' })).toBeDefined()
})

test('a much shorter run is asked about with its reason', async () => {
  serve('done')
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [question('short')], proposals: [] }))
  render(<App />)
  const sheet = await screen.findByRole('dialog', { name: 'C’est ta séance du jour ?' })
  expect(sheet.textContent).toContain('bien plus courte que prévu')
})
