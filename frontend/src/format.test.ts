import { expect, test } from 'vitest'
import { bpm, distanceName, hoursMinutes, pace, parsePace, raceTime, trendLine, when } from './format'

test('a pace is shown as m:ss /km and read in words', () => {
  expect(pace(265)).toEqual({ text: '4:25 /km', spoken: '4 minutes 25 par kilomètre' })
  expect(pace(61).spoken).toBe('1 minute 1 par kilomètre')
})

test('a typed pace accepts m:ss and its usual variants only', () => {
  expect(parsePace('4:25')).toBe(265)
  expect(parsePace(' 4.05 ')).toBe(245)
  expect(parsePace("4'30")).toBe(270)
  expect(parsePace('4:75')).toBeNull()
  expect(parsePace('425')).toBeNull()
  expect(parsePace('')).toBeNull()
})

test('times, sleep and distances read like a runner says them', () => {
  expect(raceTime(1204).text).toBe('20:04')
  expect(raceTime(6240)).toEqual({ text: '1 h 44', spoken: '1 heure 44' })
  expect(hoursMinutes(25920).text).toBe('7 h 12')
  expect(distanceName(21097)).toBe('Semi-marathon')
  expect(distanceName(1609)).toBe('1 mile')
  expect(distanceName(400)).toBe('400 m')
})

test('a trend is a line of words; a missing measure says so', () => {
  expect(trendLine(48, 50, 28, bpm).text).toBe('48 bpm · 50 il y a 4 semaines')
  expect(trendLine(48, null, 28, bpm).text).toBe('48 bpm · pas de mesure il y a 4 semaines')
  expect(trendLine(null, 50, 28, bpm).text).toBe('Pas encore de mesure')
})

test('a moment in a sentence says today, or the day', () => {
  const now = new Date(2026, 11, 27, 20, 0)
  expect(when(new Date(2026, 11, 27, 8, 0), now)).toBe('aujourd\u2019hui à 8 h 00')
  expect(when(new Date(2026, 11, 26, 18, 12), now)).toBe('le 26 déc. à 18 h 12')
})
