import type { ReactElement } from 'react'
import { TABS, type TabId } from './navigation'

const ICONS: Record<TabId, ReactElement> = {
  home: <path d="M4 11.5 13 4l9 7.5V22h-6v-6h-6v6H4z" />,
  plan: (
    <>
      <rect x="4" y="5" width="18" height="17" rx="3" />
      <path d="M4 10h18M9 3v4M17 3v4" />
    </>
  ),
  sync: <path d="M21 9a8 8 0 0 0-14.5-3M5 4v4h4M5 17a8 8 0 0 0 14.5 3M21 22v-4h-4" />,
  profile: (
    <>
      <circle cx="13" cy="9" r="4.5" />
      <path d="M4.5 22a8.5 8.5 0 0 1 17 0" />
    </>
  ),
}

type Props = {
  active: TabId
  onSelect: (tab: TabId) => void
  // An alert dot on a tab, with what VoiceOver says (« Synchro, erreur de synchro »).
  alerts?: Partial<Record<TabId, string>>
}

export default function TabBar({ active, onSelect, alerts = {} }: Props) {
  return (
    <nav className="tab-bar" aria-label="Onglets">
      {TABS.map(({ id, label }) => (
        <button
          key={id}
          type="button"
          className="tab"
          aria-current={id === active ? 'page' : undefined}
          aria-label={alerts[id] ? `${label}, ${alerts[id]}` : undefined}
          onClick={() => onSelect(id)}
        >
          <span className="tab__icon-wrap">
          <svg
            className="tab__icon"
            viewBox="0 0 26 26"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            {ICONS[id]}
          </svg>
          {alerts[id] && <span className="tab__dot" aria-hidden="true" />}
          </span>
          {label}
        </button>
      ))}
    </nav>
  )
}
