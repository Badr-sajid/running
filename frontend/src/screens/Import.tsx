import { useEffect, useState } from 'react'
import { percent, readImport, startImport } from '../data/api'
import { sourceCause } from '../data/causes'
import { offlineReason, useConnection } from '../data/connection'
import { ApiError } from '../data/http'
import { useResource } from '../data/useResource'
import ConnectionBanner from '../ui/ConnectionBanner'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'
import SecondaryButton from '../ui/SecondaryButton'

const POLL_MS = 3000

// Onboarding: the history arrives by batches, newest first (FR-1, UX-DR: import).
export default function Import({ onContinue }: { onContinue: () => void }) {
  const { reach } = useConnection()
  const history = useResource('history-import', readImport)
  const [starting, setStarting] = useState(false)
  const [startError, setStartError] = useState<string | null>(null)
  const status = history.data?.status
  const { reload, replace } = history

  // The batches run on the server: the screen only reads their progress.
  useEffect(() => {
    if (status !== 'running') return
    const timer = setInterval(reload, POLL_MS)
    return () => clearInterval(timer)
  }, [status, reload])

  async function start() {
    setStarting(true)
    setStartError(null)
    try {
      replace(await startImport())
    } catch (error) {
      const code = error instanceof ApiError ? error.code : null
      setStartError(error instanceof ApiError && error.network ? null : sourceCause(code))
    } finally {
      setStarting(false)
    }
  }

  const data = history.data
  const offline = offlineReason(reach)
  const cause = startError ?? (status === 'failed' ? sourceCause(data?.error_code) : null)

  return (
    <main className="screen">
      <ConnectionBanner />
      <div className="screen-header">
        <ScreenTitle>Importer ton historique</ScreenTitle>
        <p className="sub">
          Je récupère d&apos;abord tes 12 derniers mois. Le reste arrive ensuite, parfois sur plusieurs jours :
          tu peux continuer.
        </p>
      </div>

      {data && status !== 'not_started' && (
        <div className="progress">
          <div
            className="progress__track"
            role="progressbar"
            aria-label="Import de l'historique"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={percent(data)}
          >
            <div className="progress__fill" style={{ width: `${percent(data)}%` }} />
          </div>
          <p role="status">
            {status === 'done'
              ? 'Tout ton historique est là.'
              : data.ready
                ? `Tes 12 derniers mois sont là. Le reste continue : ${percent(data)} %.`
                : `${percent(data)} % importés.`}
          </p>
        </div>
      )}

      {cause && (
        <div className="button-block">
          <p role="alert" className="banner banner--warning">
            L&apos;import s&apos;est arrêté : {cause}.
          </p>
          <SecondaryButton onPress={() => void start()} busy={starting} disabledReason={offline}>
            Réessayer
          </SecondaryButton>
        </div>
      )}

      {(!data || status === 'not_started') && !cause ? (
        <PrimaryButton onPress={() => void start()} busy={starting} disabledReason={offline}>
          {starting ? 'Démarrage…' : 'Importer ton historique'}
        </PrimaryButton>
      ) : (
        <PrimaryButton
          onPress={onContinue}
          disabledReason={data?.ready ? undefined : 'Continuer dès que tes 12 derniers mois sont là.'}
        >
          Continuer
        </PrimaryButton>
      )}
    </main>
  )
}
