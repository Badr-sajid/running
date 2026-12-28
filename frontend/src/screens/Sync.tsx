import { percent, readImport } from '../data/api'
import { backupCause, sourceCause } from '../data/causes'
import { offlineReason, useConnection } from '../data/connection'
import { useSync } from '../data/sync'
import { useResource } from '../data/useResource'
import { km, moment, when } from '../format'
import ScreenTitle from '../ui/ScreenTitle'
import SecondaryButton from '../ui/SecondaryButton'
import SyncIndicator from '../ui/SyncIndicator'
import { usePullToRefresh } from '../usePullToRefresh'
import Publication from './Publication'

// The state of the sync, no log (FR-10, UX-DR40, UX-DR42).
export default function Sync() {
  const { reach } = useConnection()
  const { status, running, refresh } = useSync()
  const history = useResource('history-import', readImport)
  usePullToRefresh(refresh)
  const data = status.data
  const run = data?.last_run
  const importing = history.data && history.data.status !== 'done' && history.data.status !== 'not_started'

  return (
    <>
      <SyncIndicator />
      <ScreenTitle>Synchro</ScreenTitle>

      <section className="section" aria-labelledby="reception">
        <h2 id="reception" className="section-label">
          Réception des Courses
        </h2>
        {!data || data.reception_ok === null ? (
          <p className="body">Pas encore de synchro.</p>
        ) : data.reception_ok ? (
          <p className="body">
            <span aria-hidden="true">✅ </span>
            {!run
              ? 'Aucune Course reçue pour l’instant.'
              : run.figures_hidden || run.distance_m === null
                ? `Dernière Course reçue ${when(new Date(run.started_at))} : Ressenti à donner.`
                : `Dernière Course reçue : ${km(run.distance_m)}, ${when(new Date(run.started_at))}.`}
          </p>
        ) : (
          <p className="banner banner--warning">
            <span aria-hidden="true">⚠️ </span>
            <span className="visually-hidden">Attention : </span>
            Réception des Courses arrêtée : {sourceCause(data.reception_code)}. Ton profil est conservé.
          </p>
        )}
        {data?.last_sync_at && (
          <p className="meta">
            {data.reception_ok ? 'Synchro' : 'Dernière synchro réussie'} : {moment(new Date(data.last_sync_at))}
          </p>
        )}
        {importing && history.data && (
          <p className="body">Import de l&apos;historique : {percent(history.data)} %</p>
        )}
        <SecondaryButton onPress={refresh} busy={running} disabledReason={offlineReason(reach)}>
          {running ? 'Synchro…' : 'Rafraîchir'}
        </SecondaryButton>
        <p className="meta">Ouvre HealthFit pour envoyer tes séances et remonter tes courses.</p>
      </section>

      <Publication />

      <section className="section" aria-labelledby="backup">
        <h2 id="backup" className="section-label">
          Sauvegarde
        </h2>
        {!data || data.backup.state === 'none' ? (
          <p className="body">Pas encore de sauvegarde.</p>
        ) : data.backup.state === 'ok' && data.backup.last_success_at ? (
          <p className="body">
            <span aria-hidden="true">✅ </span>
            Dernière sauvegarde : {moment(new Date(data.backup.last_success_at))}
          </p>
        ) : (
          <>
            <p className="banner banner--warning">
              <span aria-hidden="true">⚠️ </span>
              <span className="visually-hidden">Attention : </span>
              Sauvegarde en échec : {backupCause(data.backup.cause)}. Tes données sont toujours là.
            </p>
            {data.backup.last_success_at && (
              <p className="meta">Dernière sauvegarde réussie : {moment(new Date(data.backup.last_success_at))}</p>
            )}
          </>
        )}
      </section>
    </>
  )
}
