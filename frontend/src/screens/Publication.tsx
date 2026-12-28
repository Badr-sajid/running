import { useState } from 'react'
import { sourceCause } from '../data/causes'
import { offlineReason, useConnection } from '../data/connection'
import { ApiError } from '../data/http'
import { readPublication, resync } from '../data/plans'
import { useResource } from '../data/useResource'
import { moment, weekdayDayMonth } from '../format'
import SecondaryButton from '../ui/SecondaryButton'

const DISABLED = 'La publication est désactivée sur ce serveur jusqu’au lancement.'

// Synchro › Publication (FR-10, AD-5): ⚠️ with the cause and the last Séance published;
// disabled is an information, never a ⚠️ (AR59).
export default function Publication() {
  const { reach } = useConnection()
  const view = useResource('publication', readPublication)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const data = view.data
  const last = data?.last_published_workout

  async function again() {
    setBusy(true)
    setError(null)
    try {
      await resync()
      view.reload()
    } catch (e) {
      setError(e instanceof ApiError && e.code === 'PUBLICATION_DISABLED' ? DISABLED : 'Rien n’est reparti : réessaie.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="section" aria-labelledby="publication">
      <h2 id="publication" className="section-label">
        Publication
      </h2>
      {!data || data.disabled ? (
        <p className="body">Publication désactivée : tes séances ne partent pas encore vers ta montre.</p>
      ) : data.ok === false ? (
        <p className="banner banner--warning">
          <span aria-hidden="true">⚠️ </span>
          <span className="visually-hidden">Attention : </span>
          Publication arrêtée : {sourceCause(data.code)}. Ton Plan est conservé.
        </p>
      ) : data.ok ? (
        <p className="body">
          <span aria-hidden="true">✅ </span>Séances publiées.
          {data.pending > 0 && ` ${data.pending} en attente.`}
        </p>
      ) : (
        <p className="body">Rien de publié pour l’instant.</p>
      )}
      {last && (
        <p className="meta">
          Dernière séance publiée : {last.name}, {weekdayDayMonth(last.day)}
          {data?.last_published_at && ` (${moment(new Date(data.last_published_at))})`}
        </p>
      )}
      {data?.ok && <p className="meta">Ouvre HealthFit pour envoyer tes séances à ta montre.</p>}
      {data?.hr_zones_changed && (
        <p className="body">
          Tes zones de FC ont changé dans intervals.icu. Les séances de ton Plan actuel gardent leurs cibles.
        </p>
      )}
      {error && <p className="field__error">{error}</p>}
      <SecondaryButton
        onPress={again}
        busy={busy}
        disabledReason={data?.disabled ? DISABLED : offlineReason(reach)}
      >
        Resynchroniser
      </SecondaryButton>
    </section>
  )
}
