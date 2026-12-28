// Calls to the API: a stable error code, or a network failure (no answer at all).
export class ApiError extends Error {
  readonly code: string | null
  readonly network: boolean
  // A refusal written for the athlete, and the values that go with it (AD-18).
  readonly detail: string | null
  readonly data: Record<string, string>

  constructor(code: string | null, network: boolean, detail: string | null = null, data: Record<string, string> = {}) {
    super(code ?? 'NETWORK')
    this.code = code
    this.network = network
    this.detail = detail
    this.data = data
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
  const problem = answer.error as { code?: string; detail?: string | null; data?: Record<string, string> | null } | undefined
  throw new ApiError(problem?.code ?? 'UNKNOWN', false, problem?.detail ?? null, problem?.data ?? {})
}
