import { fireEvent, render, screen, within } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { getMe, putFirstName } from './api'
import App from './App'
import { answered, serve } from './test/api'

test('the first opening asks only for the first name, without the tab bar', async () => {
  serve('welcome', null)
  render(<App />)

  expect(await screen.findByRole('heading', { name: 'Bienvenue' })).toBeDefined()
  expect(screen.getAllByRole('textbox')).toHaveLength(1)
  expect(screen.getByLabelText('Ton prénom')).toBeDefined()
  expect(screen.queryByRole('navigation', { name: 'Onglets' })).toBeNull()
})

test('continue is disabled with its reason above, and leads to the field', async () => {
  serve('welcome', null)
  render(<App />)
  const button = await screen.findByRole('button', { name: 'Continuer' })

  expect(button.getAttribute('aria-disabled')).toBe('true')
  expect(screen.getByText('Écris ton prénom pour continuer.')).toBeDefined()
  fireEvent.click(button)

  expect(putFirstName).not.toHaveBeenCalled()
  expect(document.activeElement).toBe(screen.getByLabelText('Ton prénom'))
})

test('after the first name comes the import, still without the tab bar', async () => {
  serve('welcome', null)
  vi.mocked(putFirstName).mockResolvedValue(answered({ first_name: 'Badr', onboarding: 'import' }))
  render(<App />)

  fireEvent.change(await screen.findByLabelText('Ton prénom'), { target: { value: 'Badr' } })
  fireEvent.click(screen.getByRole('button', { name: 'Continuer' }))

  expect(await screen.findByRole('heading', { name: 'Importer ton historique' })).toBeDefined()
  expect(vi.mocked(putFirstName).mock.calls[0][0].body).toEqual({ first_name: 'Badr' })
  expect(screen.queryByRole('navigation', { name: 'Onglets' })).toBeNull()
})

test('a refused first name is shown as an error on the field', async () => {
  serve('welcome', null)
  vi.mocked(putFirstName).mockResolvedValue({ data: undefined, error: { code: 'FIRST_NAME_TOO_LONG' } } as never)
  render(<App />)

  const field = await screen.findByLabelText('Ton prénom')
  fireEvent.change(field, { target: { value: 'Badr' } })
  fireEvent.click(screen.getByRole('button', { name: 'Continuer' }))

  expect(await screen.findByText('Erreur : 40 caractères au plus.')).toBeDefined()
  expect(field.getAttribute('aria-invalid')).toBe('true')
})

test('once onboarded, the app opens on Accueil with its four tabs', async () => {
  serve('done')
  render(<App />)

  expect(await screen.findByRole('heading', { name: 'Salut Badr' })).toBeDefined()
  const tabs = screen.getByRole('navigation', { name: 'Onglets' })
  expect(within(tabs).getAllByRole('button').map((tab) => tab.textContent)).toEqual([
    'Accueil',
    'Plan',
    'Synchro',
    'Profil',
  ])
})

test('each tab opens, and a new tap on the active tab goes back to the top of its stack', async () => {
  serve('done')
  render(<App />)
  const tabs = within(await screen.findByRole('navigation', { name: 'Onglets' }))

  for (const name of ['Plan', 'Synchro', 'Profil', 'Accueil']) {
    fireEvent.click(tabs.getByRole('button', { name: new RegExp(`^${name}`) }))
    expect(tabs.getByRole('button', { name: new RegExp(`^${name}`) }).getAttribute('aria-current')).toBe('page')
  }

  fireEvent.click(tabs.getByRole('button', { name: 'Plan' }))
  fireEvent.click(screen.getByRole('button', { name: 'Profil coureur' }))
  expect(await screen.findByRole('heading', { name: 'Profil coureur' })).toBeDefined()

  vi.mocked(window.scrollTo).mockClear()
  fireEvent.click(tabs.getByRole('button', { name: 'Plan' }))

  expect(screen.getByRole('heading', { name: 'Plan' })).toBeDefined()
  expect(window.scrollTo).toHaveBeenCalledWith({ top: 0 })
})

test('without a Plan, the Plan hub offers Historique and Profil coureur', async () => {
  serve('done')
  render(<App />)
  const tabs = within(await screen.findByRole('navigation', { name: 'Onglets' }))

  fireEvent.click(tabs.getByRole('button', { name: 'Plan' }))

  expect(screen.getAllByRole('listitem').map((row) => row.textContent)).toEqual(['Historique›', 'Profil coureur›'])
})

test('the first name can be changed from Profil', async () => {
  serve('done')
  vi.mocked(putFirstName).mockResolvedValue(answered({ first_name: 'Bader', onboarding: 'done' }))
  render(<App />)
  const tabs = within(await screen.findByRole('navigation', { name: 'Onglets' }))

  fireEvent.click(tabs.getByRole('button', { name: 'Profil' }))
  fireEvent.click(screen.getByRole('button', { name: 'Prénom, Badr' }))
  fireEvent.change(screen.getByLabelText('Ton prénom'), { target: { value: 'Bader' } })
  fireEvent.click(screen.getByRole('button', { name: 'Enregistrer' }))

  expect(await screen.findByRole('button', { name: 'Prénom, Bader' })).toBeDefined()
})

test('an unreachable server with nothing in cache says so and offers to retry', async () => {
  serve('done')
  vi.mocked(getMe).mockRejectedValueOnce(new Error('offline'))
  render(<App />)

  expect((await screen.findByRole('alert')).textContent).toContain('vérifie Tailscale')
  fireEvent.click(screen.getByRole('button', { name: 'Réessayer' }))

  expect(await screen.findByRole('heading', { name: 'Salut Badr' })).toBeDefined()
})
