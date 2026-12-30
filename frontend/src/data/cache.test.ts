import { afterEach, describe, expect, it } from 'vitest'
import { readCache, writeCache } from './cache'

describe('offline copies', () => {
  afterEach(() => localStorage.clear())

  it('reads back what this build kept', () => {
    writeCache('runner-profile', { fatigue: { episodes: [] } }, new Date('2026-12-30T08:00:00Z'))
    expect(readCache('runner-profile')?.data).toEqual({ fatigue: { episodes: [] } })
  })

  it('ignores a copy kept by an older build, whose shape may lack fields', () => {
    localStorage.setItem('running:cache:runner-profile', JSON.stringify({ data: { validated: true }, at: '2026-12-01T08:00:00Z' }))
    expect(readCache('runner-profile')).toBeNull()
  })
})
