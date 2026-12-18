import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { getHealth } from './api'
import ServerStatus from './ServerStatus'

vi.mock('./api', () => ({ getHealth: vi.fn() }))

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

test('says the server is reachable when health answers ok', async () => {
  vi.mocked(getHealth).mockResolvedValue({ data: { status: 'ok' }, error: undefined } as never)

  render(<ServerStatus />)

  expect(await screen.findByText('Serveur joignable')).toBeDefined()
})

test('says the server is unreachable when health returns an error', async () => {
  vi.mocked(getHealth).mockResolvedValue({ data: undefined, error: {} } as never)

  render(<ServerStatus />)

  expect(await screen.findByText('Serveur injoignable — vérifie Tailscale')).toBeDefined()
})

test('says the server is unreachable when the request fails', async () => {
  vi.mocked(getHealth).mockRejectedValue(new TypeError('Failed to fetch'))

  render(<ServerStatus />)

  expect(await screen.findByText('Serveur injoignable — vérifie Tailscale')).toBeDefined()
})