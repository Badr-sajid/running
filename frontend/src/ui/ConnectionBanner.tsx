import { moment } from '../format'
import { useConnection } from '../data/connection'

// Two distinct banners: no network, or a silent server (UX-DR43). Read-only meanwhile.
export default function ConnectionBanner() {
  const { reach, lastContact } = useConnection()
  if (reach === 'online') return null
  const since = lastContact ? ` Données de ${moment(lastContact)}.` : ''
  return (
    <p role="status" className="banner banner--warning">
      {reach === 'offline'
        ? `Hors ligne — lecture seule.${since}`
        : `Serveur injoignable — vérifie Tailscale.${since}`}
    </p>
  )
}
