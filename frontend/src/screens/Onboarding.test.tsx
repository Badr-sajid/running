import { fireEvent, render, screen, within } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { getHistoryImport, getRunnerProfile, postHistoryImport, putRunnerProfile } from '../api'
import App from '../App'
import { answered, importStatus, profile, refused, serve } from '../test/api'

async function atImport() {
  serve('import')
  render(<App />)
  return screen.findByRole('heading', { name: 'Importer ton historique' })
}

test('the import starts on request and shows its progress, Continuer waiting for 12 months', async () => {
  await atImport()
  vi.mocked(postHistoryImport).mockResolvedValue(answered(importStatus()))
  // Once started, the server reads it back as running: a poll or a late first read
  // must not bring back "not started" under a slow full run.
  vi.mocked(getHistoryImport).mockResolvedValue(answered(importStatus()))
  expect(screen.getByText(/Je récupère d.abord tes 12 derniers mois/)).toBeDefined()

  fireEvent.click(screen.getByRole('button', { name: 'Importer ton historique' }))

  // A full run under load can take more than the default second to render it.
  const bar = await screen.findByRole('progressbar', { name: "Import de l'historique" }, { timeout: 3000 })
  expect(bar.getAttribute('aria-valuenow')).toBe('21')
  const next = screen.getByRole('button', { name: 'Continuer' })
  expect(next.getAttribute('aria-disabled')).toBe('true')
  expect(screen.getByText('Continuer dès que tes 12 derniers mois sont là.')).toBeDefined()
})

test('a reopening finds the exact progress, and Continuer once 12 months are there', async () => {
  serve('import')
  vi.mocked(getHistoryImport).mockResolvedValue(answered(importStatus({ batches_done: 12, ready: true })))
  render(<App />)

  expect(await screen.findByText('Tes 12 derniers mois sont là. Le reste continue : 85 %.')).toBeDefined()
  fireEvent.click(screen.getByRole('button', { name: 'Continuer' }))

  expect(await screen.findByRole('heading', { name: 'Ton profil coureur' })).toBeDefined()
})

test('a failed batch shows its cause and Réessayer resumes the import', async () => {
  serve('import')
  vi.mocked(getHistoryImport).mockResolvedValue(
    answered(importStatus({ status: 'failed', error_code: 'INTERVALS_KEY_REFUSED' })),
  )
  vi.mocked(postHistoryImport).mockResolvedValue(answered(importStatus()))
  render(<App />)

  expect((await screen.findByRole('alert')).textContent).toBe("L'import s'est arrêté : clé intervals.icu refusée.")
  fireEvent.click(screen.getByRole('button', { name: 'Réessayer' }))

  expect(postHistoryImport).toHaveBeenCalledTimes(1)
})

test('a key refused at the start says so on the spot', async () => {
  await atImport()
  vi.mocked(postHistoryImport).mockResolvedValue(refused('INTERVALS_KEY_REFUSED'))

  fireEvent.click(screen.getByRole('button', { name: 'Importer ton historique' }))

  expect((await screen.findByRole('alert')).textContent).toBe("L'import s'est arrêté : clé intervals.icu refusée.")
})

async function atProfileForm() {
  serve('import')
  vi.mocked(getHistoryImport).mockResolvedValue(answered(importStatus({ ready: true })))
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Continuer' }))
  await screen.findByRole('heading', { name: 'Ton profil coureur' })
  return screen.findByLabelText("Seuil d'allure (min/km)") as Promise<HTMLInputElement>
}

test('the form proposes the estimate with its window, imported values read-only', async () => {
  const field = await atProfileForm()

  expect(field.value).toBe('4:25')
  expect(screen.getByText(/^Estimé sur tes 16 dernières semaines\./)).toBeDefined()
  expect(screen.getByText('20:04 · nov. 2026')).toBeDefined()
  expect(screen.getByText('1 h 44 · sept. 2026')).toBeDefined()
  expect(screen.getByText('Sur tes courses depuis le 22 nov. 2025.')).toBeDefined()
  expect(screen.getByText('49 bpm · 52 il y a 4 semaines')).toBeDefined()
  expect(screen.getByText('7 h 12 · pas de mesure il y a 4 semaines')).toBeDefined()
  expect(screen.getByText('indicatif')).toBeDefined()
})

test('without an estimate, the form asks for one and the button says why', async () => {
  serve('import')
  vi.mocked(getHistoryImport).mockResolvedValue(answered(importStatus({ ready: true })))
  vi.mocked(getRunnerProfile).mockResolvedValue(
    answered(profile({ threshold_proposal: { s_per_km: null, reason: '1 distance(s) exploitable(s)' } })),
  )
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Continuer' }))
  const field = await screen.findByLabelText("Seuil d'allure (min/km)")

  expect(screen.getByText('Pas assez de courses récentes pour l’estimer. Saisis ton seuil pour continuer.')).toBeDefined()
  const button = screen.getByRole('button', { name: 'Valider mon profil' })
  expect(button.getAttribute('aria-disabled')).toBe('true')
  expect(screen.getByText('Saisis ton Seuil d’allure pour continuer.')).toBeDefined()
  fireEvent.click(button)
  expect(document.activeElement).toBe(field)
})

test('an impossible threshold is refused with the validated message', async () => {
  const field = await atProfileForm()

  fireEvent.change(field, { target: { value: '1:30' } })
  fireEvent.blur(field)

  expect(screen.getByText('Erreur : Cette allure paraît impossible. Vérifie les minutes et les secondes.')).toBeDefined()
  expect(screen.getByRole('button', { name: 'Valider mon profil' }).getAttribute('aria-disabled')).toBe('true')
})

test('days: several available, one long run among them, each chip saying its state', async () => {
  await atProfileForm()
  const available = within(screen.getByRole('group', { name: 'Jours disponibles' }))
  const longRun = within(screen.getByRole('radiogroup', { name: 'Jour de la sortie longue' }))

  fireEvent.click(available.getByRole('checkbox', { name: 'mardi' }))
  fireEvent.click(available.getByRole('checkbox', { name: 'dimanche' }))
  expect(longRun.getByRole('radio', { name: 'lundi' }).getAttribute('aria-disabled')).toBe('true')
  fireEvent.click(longRun.getByRole('radio', { name: 'dimanche' }))
  expect(longRun.getByRole('radio', { name: 'dimanche' }).getAttribute('aria-checked')).toBe('true')
  expect(longRun.getByRole('radio', { name: 'dimanche' }).textContent).toBe('✓ Dim')

  // Making the long run day unavailable asks for another one.
  fireEvent.click(available.getByRole('checkbox', { name: 'dimanche' }))
  expect(longRun.getByRole('radio', { name: 'dimanche' }).getAttribute('aria-checked')).toBe('false')
  expect(screen.getByText('Choisis le jour de ta sortie longue.')).toBeDefined()
})

test('validating sends the profile and the threshold together, then opens the app', async () => {
  await atProfileForm()
  vi.mocked(putRunnerProfile).mockResolvedValue(answered(profile({ validated: true })))
  fireEvent.click(screen.getByRole('checkbox', { name: 'mardi' }))
  fireEvent.click(screen.getByRole('checkbox', { name: 'dimanche' }))
  fireEvent.click(screen.getByRole('radio', { name: 'dimanche' }))
  fireEvent.change(screen.getByLabelText('Blessures passées'), { target: { value: ' Périostite ' } })

  fireEvent.click(screen.getByRole('button', { name: 'Valider mon profil' }))

  expect(await screen.findByRole('heading', { name: 'Salut Badr' })).toBeDefined()
  expect(vi.mocked(putRunnerProfile).mock.calls[0][0].body).toMatchObject({
    available_days: ['tue', 'sun'],
    long_run_day: 'sun',
    injuries_past: 'Périostite',
    threshold_s_per_km: 265,
  })
})

test('fewer than five HR zones are said at once, with what to fix', async () => {
  serve('import')
  vi.mocked(getHistoryImport).mockResolvedValue(answered(importStatus({ ready: true })))
  vi.mocked(getRunnerProfile).mockResolvedValue(
    answered(profile({ hr_zones: { bounds: [140, 165, 190], imported_count: 3, too_few: true } })),
  )
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Continuer' }))

  expect(await screen.findByText(/il m.en faut au moins cinq/)).toBeDefined()
})
