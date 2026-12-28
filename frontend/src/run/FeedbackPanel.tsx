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
    <section className="section" aria-labelledby="feedback" aria-live="polite">
      <h2 id="feedback" className="section-label">
        Mon avis (IA)
      </h2>
      {!f || generating ? (
        <p className="meta" aria-busy="true">
          Analyse en cours…
        </p>
      ) : f.status === 'ready' ? (
        <dl className="feedback">
          <dt>Point fort</dt>
          <dd>{f.strength}</dd>
          <dt>À améliorer</dt>
          <dd>{f.improvement}</dd>
          <dt>Pour la suite</dt>
          <dd>{f.consequence}</dd>
        </dl>
      ) : (
        <>
          <p className="body">
            {f.status === 'failed' && f.failure_cause === 'technical' ? 'Erreur d’analyse.' : 'Avis indisponible.'}
            {' '}
            Tes données et ta Conformité restent valables.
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
            <SecondaryButton onPress={() => act(() => stopFeedback(runId))} busy={busy} disabledReason={offlineReason(reach)}>
              Arrêter l’analyse
            </SecondaryButton>
          )}
        </>
      )}
    </section>
  )
}
