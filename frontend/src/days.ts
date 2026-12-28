export const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const
export type Day = (typeof DAYS)[number]

// Short label shown on a chip, and the full name read by VoiceOver.
export const DAY_NAMES: Record<Day, [string, string]> = {
  mon: ['lun.', 'lundi'],
  tue: ['mar.', 'mardi'],
  wed: ['mer.', 'mercredi'],
  thu: ['jeu.', 'jeudi'],
  fri: ['ven.', 'vendredi'],
  sat: ['sam.', 'samedi'],
  sun: ['dim.', 'dimanche'],
}

export const dayName = (day: Day) => DAY_NAMES[day][1]
