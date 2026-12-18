import { render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { getHealth } from './api'
import App from './App'

vi.mock('./api', () => ({ getHealth: vi.fn() }))

test('shows the app name', async () => {
  vi.mocked(getHealth).mockResolvedValue({ data: { status: 'ok' }, error: undefined } as never)

  render(<App />)

  expect(screen.getByRole('heading', { name: 'running' })).toBeDefined()
  expect(await screen.findByText('Serveur joignable')).toBeDefined()
})
