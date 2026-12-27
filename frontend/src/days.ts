export const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const
export type Day = (typeof DAYS)[number]

// Short label shown on a chip, and the full name read by VoiceOver.
export const DAY_NAMES: Record<Day, [string, string]> = {
  mon: ['Lun', 'lundi'],
  tue: ['Mar', 'mardi'],
  wed: ['Mer', 'mercredi'],
  thu: ['Jeu', 'jeudi'],
  fri: ['Ven', 'vendredi'],
  sat: ['Sam', 'samedi'],
  sun: ['Dim', 'dimanche'],
}

export const dayName = (day: Day) => DAY_NAMES[day][1]
