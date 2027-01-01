import type { SessionType } from '../api'

export const KIND_NAMES: Record<SessionType, string> = {
  easy: 'Footing',
  long: 'Sortie longue',
  recovery: 'Récupération',
  tempo: 'Tempo',
  threshold: 'Seuil',
  interval: 'Fractionné',
  race_pace: 'Allure de course',
  hills: 'Côtes',
  strides: 'Footing + lignes droites',
  test: 'Test',
  race: 'Épreuve',
}

// The three steps of a generation, as the waiting screen shows them (UX-DR16).
export const STEPS = ['profile', 'method', 'guards'] as const
export const STEP_NAMES: Record<string, string> = {
  profile: 'Profil lu',
  method: 'Méthode choisie',
  guards: 'Garde-fous vérifiés',
}

export const METHOD_NAMES: Record<string, string> = {
  daniels: 'Daniels',
  polarized: 'Polarisée',
}

export const BLOCK_NAMES: Record<string, string> = {
  warmup: 'Échauffement',
  active: 'Corps de séance',
  recovery: 'Récupération',
  cooldown: 'Retour au calme',
}

// Distances offered in « Nouvel Objectif »; any other in metres.
export const GOAL_DISTANCES = [
  { metres: 5000, label: '5 km' },
  { metres: 10000, label: '10 km' },
  { metres: 21097, label: 'Semi-marathon' },
  { metres: 42195, label: 'Marathon' },
]

// The word of a Séance's state (UX-DR39): « manquée » and « annulée » stay neutral,
// no reproach; a planned Séance carries no badge.
export const STATUS_NAMES: Record<string, string | null> = {
  planned: null,
  done: 'réalisée',
  missed: 'manquée',
  cancelled: 'annulée',
}

// The usage rule, shown when the Plan is validated and while it runs (AR61). Since the
// epics 6 and 7, « Empêchement » adapts the Plan: nothing to cancel nor stop by hand.
export const USAGE_RULE = 'Malade ou blessé : passe par « Empêchement », ton plan s’adapte.'

// The named intensities of « Modifier à la main » (story 6.2): never a free value.
export const REF_NAMES: Record<string, string> = {
  Z1: 'Zone 1',
  Z2: 'Zone 2',
  Z3: 'Zone 3',
  Z4: 'Zone 4',
  Z5: 'Zone 5',
  E: 'Endurance (E)',
  M: 'Marathon (M)',
  T: 'Seuil (T)',
  I: 'Intervalles (I)',
  R: 'Répétitions (R)',
  GOAL: 'Allure visée',
}
