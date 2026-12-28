import { fireEvent, render, screen, within } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { getRunnerProfile, getSyncStatus, postPaceThresholdCorrection, postSync, putRunnerProfileDetails } from '../api'
import App from '../App'
import { answered, serve, syncStatus, threshold, validated } from '../test/api'

async function openTab(name: string) {
  render(<App />)
  const tabs = within(await screen.findByRole('navigation', { name: 'Onglets' }))
  fireEvent.click(tabs.getByRole('button', { name: new RegExp(`^${name}`) }))
}

async function atRunnerProfile() {
  serve('done')
  await openTab('Plan')
  fireEvent.click(screen.getByRole('button', { name: 'Profil coureur' }))
  await screen.findByRole('heading', { name: 'Profil coureur' })
}

test('Profil coureur shows records, trends in words, the dated threshold and the details', async () => {
  await atRunnerProfile()

  expect(
    await screen.findByRole('button', { name: "Seuil d'allure, 4 minutes 25 par kilomètre, depuis le 27 déc." }),
  ).toBeDefined()
  expect(screen.getByText('49 bpm · 52 il y a 4 semaines')).toBeDefined()
  expect(screen.getByText('42 · 38 il y a 4 semaines')).toBeDefined()
  expect(screen.getByText('mardi, jeudi, dimanche')).toBeDefined()
  expect(screen.getByText('10 janv. – 17 janv. 2027 (Ski)')).toBeDefined()
})

test('the fatigue follow-up counts the days of its Ligne de base, and says when sleep is missing', async () => {
  await atRunnerProfile()
  const section = within(await screen.findByRole('region', { name: 'Suivi de la fatigue' }))
  expect(section.getByText('12 jours sur 28')).toBeDefined()
  expect(section.getByText('Non reçue : signal ignoré')).toBeDefined()
  expect(section.getByText(/Observation seule/)).toBeDefined()
})

test('an observed fatigue shows in the follow-up with its measured gap, the Plan untouched', async () => {
  serve('done')
  vi.mocked(getRunnerProfile).mockResolvedValue(
    answered(
      {
        ...validated(),
        fatigue: {
          observation_only: true,
          signals: [],
          episodes: [
            {
              triggered_on: '2026-12-20',
              ended_on: null,
              measured: [{ name: 'resting_hr', gap: 2, recent: 56, mean: 52 }],
            },
          ],
        },
      },
    ),
  )
  await openTab('Plan')
  fireEvent.click(screen.getByRole('button', { name: 'Profil coureur' }))
  const section = within(await screen.findByRole('region', { name: 'Suivi de la fatigue' }))
  expect(section.getByText('Fatigue observée depuis le 20 déc.')).toBeDefined()
  expect(section.getByText('3 Courses 🥵 d’affilée · FC au repos 56 bpm sur 7 jours, habituel 52 bpm')).toBeDefined()
})

test('details are edited without validating the whole profile again', async () => {
  await atRunnerProfile()
  vi.mocked(putRunnerProfileDetails).mockResolvedValue(answered(validated()))
  fireEvent.click(await screen.findByRole('button', { name: 'Modifier' }))
  await screen.findByRole('heading', { name: 'Blessures et disponibilités' })

  fireEvent.change(screen.getByLabelText('Blessures actuelles'), { target: { value: 'Mollet' } })
  fireEvent.click(screen.getByRole('button', { name: 'Enregistrer' }))

  expect(await screen.findByRole('heading', { name: 'Profil coureur' })).toBeDefined()
  const body = vi.mocked(putRunnerProfileDetails).mock.calls[0][0].body
  expect(body).toMatchObject({ injuries_current: 'Mollet', long_run_day: 'sun' })
  expect(body).not.toHaveProperty('threshold_s_per_km')
})

test('Seuil d’allure shows the value in force and its changes, and « Corriger » applies at once', async () => {
  await atRunnerProfile()
  fireEvent.click(await screen.findByRole('button', { name: /^Seuil d'allure/ }))
  await screen.findByRole('heading', { name: "Seuil d'allure" })
  expect(await screen.findByText('en vigueur depuis le 27 déc. 2026')).toBeDefined()
  expect(screen.getByText('Estimé à la création du profil')).toBeDefined()

  const corrected = threshold()
  corrected.in_force = { s_per_km: 262, effective_from: '2026-12-27' }
  corrected.history.unshift({ s_per_km: 262, effective_from: '2026-12-27', reason: 'Corrigé par toi', origin: 'manual' })
  vi.mocked(postPaceThresholdCorrection).mockResolvedValue(answered(corrected))
  fireEvent.click(screen.getByRole('button', { name: 'Corriger' }))
  fireEvent.change(screen.getByLabelText('Nouveau seuil (min/km)'), { target: { value: '4:22' } })
  fireEvent.click(screen.getByRole('button', { name: 'Confirmer' }))

  expect(await screen.findByText('Corrigé par toi')).toBeDefined()
  expect(screen.getByText('Tes séances changent à partir de demain.')).toBeDefined()
  expect(vi.mocked(postPaceThresholdCorrection).mock.calls[0][0].body).toEqual({ s_per_km: 262 })
})

test('an out-of-range correction is refused and the old value stays', async () => {
  await atRunnerProfile()
  fireEvent.click(await screen.findByRole('button', { name: /^Seuil d'allure/ }))
  fireEvent.click(await screen.findByRole('button', { name: 'Corriger' }))

  fireEvent.change(screen.getByLabelText('Nouveau seuil (min/km)'), { target: { value: '12:00' } })

  expect(screen.getByText('Erreur : Cette allure paraît impossible. Vérifie les minutes et les secondes.')).toBeDefined()
  expect(screen.getByRole('button', { name: 'Confirmer' }).getAttribute('aria-disabled')).toBe('true')
  expect(postPaceThresholdCorrection).not.toHaveBeenCalled()
})

test('Synchro shows the last Course received and offers Rafraîchir and the HealthFit reminder', async () => {
  serve('done')
  await openTab('Synchro')

  expect(await screen.findByText(/Dernière Course reçue : 7 km, /)).toBeDefined()
  expect(screen.getByText('Ouvre HealthFit pour envoyer tes séances et remonter tes courses.')).toBeDefined()
  await vi.waitFor(() => expect(postSync).toHaveBeenCalledTimes(1)) // at opening
  await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Rafraîchir' }).getAttribute('aria-disabled')).toBeNull())
  fireEvent.click(screen.getByRole('button', { name: 'Rafraîchir' }))
  await vi.waitFor(() => expect(postSync).toHaveBeenCalledTimes(2))
})

test('a sync in error shows its cause in words and a dot on the Synchro tab', async () => {
  serve('done')
  vi.mocked(getSyncStatus).mockResolvedValue(
    answered(syncStatus({ reception_ok: false, reception_code: 'INTERVALS_QUOTA' })),
  )
  render(<App />)

  expect(await screen.findByRole('button', { name: 'Synchro, erreur de synchro' })).toBeDefined()
  fireEvent.click(screen.getByRole('button', { name: 'Synchro, erreur de synchro' }))
  expect(await screen.findByText(/Réception des Courses arrêtée : quota intervals.icu atteint/)).toBeDefined()
})

test('a failed backup shows ⚠️ and its cause on Synchro', async () => {
  serve('done')
  vi.mocked(getSyncStatus).mockResolvedValue(
    answered(
      syncStatus({ backup: { state: 'failed', last_success_at: '2026-12-26T01:31:00Z', cause: 'UPLOAD_FAILED' } }),
    ),
  )
  render(<App />)
  await screen.findByRole('heading', { name: 'Salut Badr' })
  fireEvent.click(screen.getByRole('button', { name: /^Synchro/ }))

  expect(await screen.findByText(/Sauvegarde en échec : envoi vers le stockage impossible/)).toBeDefined()
  expect(screen.getByText(/Dernière sauvegarde réussie/)).toBeDefined()
})

test('opening the app looks for new Courses once', async () => {
  serve('done')
  render(<App />)
  await screen.findByRole('heading', { name: 'Salut Badr' })

  await vi.waitFor(() => expect(postSync).toHaveBeenCalledTimes(1))
})
