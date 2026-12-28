import { fireEvent, render, screen, within } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import * as api from './api'
import App from './App'
import { writeCache } from './data/cache'
import { serve, validated } from './test/api'

function cachedThenSilent(online: boolean) {
  serve('done')
  const at = new Date(2026, 11, 27, 18, 12)
  writeCache('me', { first_name: 'Badr', onboarding: 'done' }, at)
  writeCache('runner-profile', validated(), at)
  writeCache('last-contact', true, at)
  for (const name of ['getMe', 'getRunnerProfile', 'getSyncStatus', 'getPaceThreshold', 'getHistoryImport', 'getPlanState', 'getPublication', 'getAiCost', 'getGoalForm', 'getPendingActions', 'getRuns', 'getNote'] as const) {
    vi.mocked(api[name]).mockRejectedValue(new TypeError('Failed to fetch'))
  }
  vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(online)
  render(<App />)
}

test('offline, the last version is shown with its date and a « Hors ligne » banner', async () => {
  cachedThenSilent(false)

  expect(await screen.findByRole('heading', { name: 'Salut Badr' })).toBeDefined()
  expect(screen.getByText(/^Hors ligne — lecture seule\. Données de (27 déc\. à )?18 h 12\.$/)).toBeDefined()
  expect(api.postSync).not.toHaveBeenCalled()
})

test('a silent server has its own banner pointing to Tailscale', async () => {
  cachedThenSilent(true)

  expect(await screen.findByText(/^Serveur injoignable — vérifie Tailscale\./)).toBeDefined()
})

test('meanwhile actions are disabled with their reason, and nothing is queued', async () => {
  cachedThenSilent(false)
  const tabs = within(await screen.findByRole('navigation', { name: 'Onglets' }))
  fireEvent.click(tabs.getByRole('button', { name: 'Plan' }))
  fireEvent.click(screen.getByRole('button', { name: 'Profil coureur' }))

  expect(await screen.findByText('49 bpm · 52 il y a 4 semaines')).toBeDefined()
  fireEvent.click(screen.getByRole('button', { name: 'Modifier' }))
  const save = await screen.findByRole('button', { name: 'Enregistrer' })
  expect(save.getAttribute('aria-disabled')).toBe('true')
  expect(screen.getByText('Hors ligne : disponible une fois reconnecté.')).toBeDefined()
  fireEvent.click(save)
  expect(api.putRunnerProfileDetails).not.toHaveBeenCalled()
})

test('when the network comes back, everything is read again and the banner goes', async () => {
  cachedThenSilent(false)
  await screen.findByText(/^Hors ligne/)
  serve('done')
  vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(true)

  window.dispatchEvent(new Event('online'))

  await vi.waitFor(() => expect(screen.queryByText(/^Hors ligne/)).toBeNull())
})
