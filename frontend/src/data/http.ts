// Calls to the API: a stable error code, or a network failure (no answer at all).
export class ApiError extends Error {
  readonly code: string | null
  readonly network: boolean

  constructor(code: string | null, network: boolean) {
    super(code ?? 'NETWORK')
    this.code = code
    this.network = network
  }
}

type Answer<T> = { data?: T; error?: unknown }

export const TIMEOUT_MS = 8000

export async function send<T>(request: (signal: AbortSignal) => Promise<Answer<T>>): Promise<T> {
  let answer: Answer<T>
  try {
    answer = await request(AbortSignal.timeout(TIMEOUT_MS))
  } catch {
    throw new ApiError(null, true)
  }
  if (answer.data !== undefined) return answer.data
  const code = (answer.error as { code?: string } | undefined)?.code
  throw new ApiError(code ?? 'UNKNOWN', false)
}
