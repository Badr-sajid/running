import { useEffect, useState } from 'react'
import { offlineReason, useConnection } from '../data/connection'
import { readFeedback, relaunchFeedback, stopFeedback, type FeedbackOut } from '../data/feelings'
import { useResource } from '../data/useResource'
import SecondaryButton from '../ui/SecondaryButton'

export const POLL_MS = 2000

// « Mon avis (IA) » (stories 4.7, 4.8): apart from « Tes données », which stay
// readable whatever happens to the analysis (UX-DR34).
export default function FeedbackPanel({ runId }: { runId: string }) {
  const feedback = useResource(`feedback:${runId}`, () => readFeedback(runId))
  const { reach } = useConnection()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(false)
  const f = feedback.data
  const generating = f?.status === 'generating'
  const { reload } = feedback

  useEffect(() => {
    if (!generating) return
    const timer = window.setTimeout(reload, POLL_MS)
    return () => window.clearTimeout(timer)
  }, [generating, reload, feedback.savedAt])

  const act = (action: () => Promise<FeedbackOut>) => {
    setBusy(true)
    setError(false)
    action().then(
      (next) => {
        feedback.replace(next)
        setBusy(false)
      },
      () => {
        setError(true)
        setBusy(false)
      },
    )
  }

  return (
    <section className="card ai-card" aria-labelledby="feedback" aria-live="polite">
      <h2 id="feedback" className="ai-card__title">
        {!generating && f && f.status !== 'ready' && f.status !== 'failed' ? 'Mon avis (IA) · avis indisponible' : 'Mon avis (IA)'}
      </h2>
      {!f || generating ? (
        <div aria-busy="true">
          <p className="ai-card__pending">
            <span className="pulse-dot" aria-hidden="true" />
            Analyse en cours…
          </p>
          <span className="skeleton-line" aria-hidden="true" />
          <span className="skeleton-line skeleton-line--short" aria-hidden="true" />
        </div>
      ) : f.status === 'ready' ? (
        <dl className="feedback">
          <div>
            <dt>Point fort</dt>
            <dd>{f.strength}</dd>
          </div>
          <div>
            <dt>À améliorer</dt>
            <dd>{f.improvement}</dd>
          </div>
          <div>
            <dt>Pour la suite</dt>
            <dd>{f.consequence}</dd>
          </div>
        </dl>
      ) : (
        <>
          <p className="body">
            {f.status === 'failed' && f.failure_cause === 'technical'
              ? 'Erreur d’analyse : je n’ai pas pu analyser ta course. Tes données restent justes.'
              : 'Avis indisponible pour cette séance. Tes données restent justes.'}
          </p>
          {error && (
            <p role="alert" className="banner banner--warning">
              Action non envoyée. Réessaie.
            </p>
          )}
          {f.can_relaunch && (
            <SecondaryButton onPress={() => act(() => relaunchFeedback(runId))} busy={busy} disabledReason={offlineReason(reach)}>
              Relancer
            </SecondaryButton>
          )}
          {f.status === 'failed' && (
            <button
              type="button"
              className="button-text"
              aria-disabled={busy || offlineReason(reach) ? 'true' : undefined}
              onClick={() => !busy && !offlineReason(reach) && act(() => stopFeedback(runId))}
            >
              Arrêter l’analyse
            </button>
          )}
        </>
      )}
    </section>
  )
}
