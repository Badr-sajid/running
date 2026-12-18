import { render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import App from './App'

vi.mock('./api', () => ({ getHealth: vi.fn() }))

test('shows the app name', () => {
  render(<App />)

  expect(screen.getByRole('heading', { name: 'running' })).toBeDefined()
})