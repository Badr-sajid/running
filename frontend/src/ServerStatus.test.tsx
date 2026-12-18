import { act, cleanup, render, screen } from '@testing-library/react'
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

test('checks again when the app comes back to the foreground', async () => {
  vi.mocked(getHealth).mockResolvedValue({ data: { status: 'ok' }, error: undefined } as never)
  render(<ServerStatus />)
  expect(await screen.findByText('Serveur joignable')).toBeDefined()

  vi.mocked(getHealth).mockRejectedValue(new TypeError('Failed to fetch'))
  act(() => {
    document.dispatchEvent(new Event('visibilitychange'))
  })

  expect(await screen.findByText('Serveur injoignable — vérifie Tailscale')).toBeDefined()
})

test('does not check again when the app goes to the background', async () => {
  vi.mocked(getHealth).mockResolvedValue({ data: { status: 'ok' }, error: undefined } as never)
  render(<ServerStatus />)
  expect(await screen.findByText('Serveur joignable')).toBeDefined()

  Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true })
  try {
    act(() => {
      document.dispatchEvent(new Event('visibilitychange'))
    })
  } finally {
    delete (document as { visibilityState?: unknown }).visibilityState
  }

  expect(getHealth).toHaveBeenCalledTimes(1)
})

test('stops listening once unmounted', async () => {
  vi.mocked(getHealth).mockResolvedValue({ data: { status: 'ok' }, error: undefined } as never)
  const { unmount } = render(<ServerStatus />)
  expect(await screen.findByText('Serveur joignable')).toBeDefined()

  unmount()
  document.dispatchEvent(new Event('visibilitychange'))

  expect(getHealth).toHaveBeenCalledTimes(1)
})
