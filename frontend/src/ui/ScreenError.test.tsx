import { fireEvent, render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import ScreenError from './ScreenError'

function Broken(): never {
  throw new Error('profile.fatigue is undefined')
}

test('a screen that throws says so, with its cause and a way back, never a blank page', () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  const onBack = vi.fn()
  render(
    <ScreenError onBack={onBack}>
      <Broken />
    </ScreenError>,
  )
  expect(screen.getByRole('heading', { name: 'Cet écran n’a pas pu s’afficher' })).toBeDefined()
  expect(screen.getByText('Détail : profile.fatigue is undefined')).toBeDefined()
  fireEvent.click(screen.getByRole('button', { name: 'Revenir' }))
  expect(onBack).toHaveBeenCalled()
})
