import { ApiError } from './http'

// The cause of a failure, in words (UX: « cause en clair »), from the stable codes.
const SOURCE: Record<string, string> = {
  INTERVALS_KEY_REFUSED: 'clé intervals.icu refusée',
  INTERVALS_QUOTA: 'quota intervals.icu atteint',
  INTERVALS_UNAVAILABLE: 'intervals.icu ne répond pas',
  INTERVALS_REFUSED: 'intervals.icu a refusé une Séance',
  WORKOUT_INVALID: 'une Séance n’a pas pu être écrite, les autres sont parties',
  IMPORT_FAILED: 'erreur du serveur',
  SYNC_FAILED: 'le traitement de tes Courses a échoué',
}

export const sourceCause = (code: string | null | undefined) =>
  (code && SOURCE[code]) || 'erreur du serveur'

// Why the last backup failed (story 4.14, FR10).
const BACKUP: Record<string, string> = {
  NOT_CONFIGURED: 'sauvegarde non configurée sur le serveur',
  DUMP_FAILED: 'copie des données impossible',
  UPLOAD_FAILED: 'envoi vers le stockage impossible',
  PRUNE_FAILED: 'nettoyage des anciennes sauvegardes impossible',
  STALE: 'aucune sauvegarde depuis plus d’un jour',
}

export const backupCause = (code: string | null | undefined) =>
  (code && BACKUP[code]) || 'erreur du serveur'

export const THRESHOLD_IMPOSSIBLE = 'Cette allure paraît impossible. Vérifie les minutes et les secondes.'
export const THRESHOLD_MISSING = 'Saisis ton Seuil d\u2019allure pour continuer.'

// Refusals of the profile and threshold forms.
const FORM: Record<string, string> = {
  THRESHOLD_OUT_OF_RANGE: THRESHOLD_IMPOSSIBLE,
  THRESHOLD_REQUIRED: THRESHOLD_MISSING,
  NO_AVAILABLE_DAY: 'Choisis au moins un jour disponible.',
  LONG_RUN_DAY_UNAVAILABLE: 'Choisis le jour de ta sortie longue parmi tes jours disponibles.',
  UNAVAILABILITY_ENDS_BEFORE_START: 'Une période d’indisponibilité finit avant de commencer.',
  INJURIES_TOO_LONG: 'Blessures : 2 000 caractères au plus.',
}

export const NOT_SAVED = 'Rien n’a été enregistré. Réessaie.'

export function formError(error: unknown): string {
  if (error instanceof ApiError && error.code && FORM[error.code]) return FORM[error.code]
  return NOT_SAVED
}
