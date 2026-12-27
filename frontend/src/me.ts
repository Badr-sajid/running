import { putFirstName, type Me } from './api'

export type { Me }

// Messages for the stable error codes of the API (AD-18).
const FIRST_NAME_ERRORS: Record<string, string> = {
  FIRST_NAME_EMPTY: 'écris ton prénom.',
  FIRST_NAME_TOO_LONG: '40 caractères au plus.',
}
const UNREACHABLE = 'le serveur ne répond pas. Vérifie Tailscale, puis réessaie.'

// Saves the first name; resolves to the stored profile, or throws a message to show.
export async function saveFirstName(firstName: string): Promise<Me> {
  let result
  try {
    result = await putFirstName({ body: { first_name: firstName }, signal: AbortSignal.timeout(5000) })
  } catch {
    throw new Error(UNREACHABLE)
  }
  if (result.data) return result.data
  const code = (result.error as { code?: string } | undefined)?.code
  throw new Error((code && FIRST_NAME_ERRORS[code]) || UNREACHABLE)
}
