// One function per kind of value gives both the text shown and the text read by
// VoiceOver (EXPERIENCE.md, Accessibility Floor: « Lecture vocale »).
export type Said = { text: string; spoken: string }

const plural = (n: number, word: string) => `${n} ${word}${n > 1 ? 's' : ''}`

// 265 → « 4:25 /km », read « 4 minutes 25 par kilomètre ».
export function pace(sPerKm: number): Said {
  const minutes = Math.floor(sPerKm / 60)
  const seconds = sPerKm % 60
  return {
    text: `${minutes}:${String(seconds).padStart(2, '0')} /km`,
    spoken: `${plural(minutes, 'minute')} ${seconds} par kilomètre`,
  }
}

// « m:ss » typed by the athlete → seconds per km; null when it is not a pace.
export function parsePace(typed: string): number | null {
  const match = /^\s*(\d{1,2})\s*[:.,']\s*(\d{2})\s*$/.exec(typed)
  if (!match) return null
  const [minutes, seconds] = [Number(match[1]), Number(match[2])]
  return seconds < 60 ? minutes * 60 + seconds : null
}

export const paceInput = (sPerKm: number) => pace(sPerKm).text.replace(' /km', '')

// Race time: « 22:31 », « 1 h 44 ».
export function raceTime(seconds: number): Said {
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  const rest = seconds % 60
  if (hours > 0) {
    const mm = String(minutes).padStart(2, '0')
    return { text: `${hours} h ${mm}`, spoken: `${plural(hours, 'heure')} ${minutes}` }
  }
  return {
    text: `${minutes}:${String(rest).padStart(2, '0')}`,
    spoken: `${plural(minutes, 'minute')} ${rest}`,
  }
}

// Sleep: « 7 h 12 ».
export function hoursMinutes(seconds: number): Said {
  const total = Math.round(seconds / 60)
  const [hours, minutes] = [Math.floor(total / 60), total % 60]
  return {
    text: `${hours} h ${String(minutes).padStart(2, '0')}`,
    spoken: `${plural(hours, 'heure')} ${minutes}`,
  }
}

const DISTANCES: Record<number, string> = {
  1609: '1 mile',
  21097: 'Semi-marathon',
  42195: 'Marathon',
}

export function distanceName(metres: number): string {
  if (DISTANCES[metres]) return DISTANCES[metres]
  return metres % 1000 === 0 ? `${metres / 1000} km` : `${metres} m`
}

export function km(metres: number): string {
  const value = metres / 1000
  return `${value.toLocaleString('fr-FR', { maximumFractionDigits: 1 })} km`
}

// Dates come as « 2026-12-27 » (a local day, AD-20): read without a time zone shift.
const day = (iso: string) => new Date(`${iso.slice(0, 10)}T12:00:00`)

export const dayMonthYear = (iso: string) =>
  day(iso).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })

export const monthYear = (iso: string) =>
  day(iso).toLocaleDateString('fr-FR', { month: 'short', year: 'numeric' })

export const dayMonth = (iso: string) =>
  day(iso).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' })

// « 18 h 12 », with the day when it is not today: « 26 déc. à 18 h 12 ».
export function moment(at: Date, now = new Date()): string {
  const time = `${at.getHours()} h ${String(at.getMinutes()).padStart(2, '0')}`
  if (at.toDateString() === now.toDateString()) return time
  return `${at.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' })} à ${time}`
}

// « 48 bpm · 50 il y a 4 semaines »: a trend in words, never a graph (UX-DR12).
export function trendLine(
  latest: number | null,
  before: number | null,
  days: number,
  show: (value: number) => Said,
): Said {
  if (latest === null) return { text: 'Pas encore de mesure', spoken: 'Pas encore de mesure' }
  const now = show(latest)
  const ago = days % 7 === 0 ? plural(days / 7, 'semaine') : plural(days, 'jour')
  if (before === null) {
    const none = `pas de mesure il y a ${ago}`
    return { text: `${now.text} · ${none}`, spoken: `${now.spoken}, ${none}` }
  }
  const then = show(before)
  const thenText = then.text.replace(/ (bpm)$/, '')
  return {
    text: `${now.text} · ${thenText} il y a ${ago}`,
    spoken: `${now.spoken}, ${then.spoken} il y a ${ago}`,
  }
}

export const bpm = (value: number): Said => {
  const n = Math.round(value)
  return { text: `${n} bpm`, spoken: `${n} battements par minute` }
}

export const plain = (value: number): Said => {
  const n = String(Math.round(value))
  return { text: n, spoken: n }
}

// In a sentence: « aujourd'hui à 8 h 00 », « le 26 déc. à 8 h 00 ».
export function when(at: Date, now = new Date()): string {
  const said = moment(at, now)
  return at.toDateString() === now.toDateString() ? `aujourd\u2019hui à ${said}` : `le ${said}`
}

// A heart-rate Bloc's indicative pace: « ≈ 5:40 /km », read « environ 5 minutes 40 par
// kilomètre » (story 3.14, UX-DR4).
export function approxPace(sPerKm: number): Said {
  const said = pace(sPerKm)
  return { text: `≈ ${said.text}`, spoken: `environ ${said.spoken}` }
}

// A duration in minutes: « 45 min », read « 45 minutes »; « 1 h 30 » past an hour.
export function minutes(seconds: number): Said {
  const total = Math.round(seconds / 60)
  if (total < 60) return { text: `${total} min`, spoken: plural(total, 'minute') }
  return hoursMinutes(seconds)
}

// « mar. 29 déc. »
export const weekdayDayMonth = (iso: string) =>
  day(iso).toLocaleDateString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short' })

export const fullDay = (iso: string) =>
  day(iso).toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })

// « 31 janvier » (countdown), « dim. » (a list row's day)
export const dayMonthLong = (iso: string) => day(iso).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long' })
export const weekdayShort = (iso: string) => day(iso).toLocaleDateString('fr-FR', { weekday: 'short' })

// Today on this device, as « 2026-12-29 » (display only: the server decides the day).
export function todayIso(now = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}
export const dayMonthYearLong = (iso: string) =>
  day(iso).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' })
