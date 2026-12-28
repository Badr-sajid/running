import { createContext, useContext } from 'react'

export type TabId = 'home' | 'plan' | 'sync' | 'profile'

export const TABS: { id: TabId; label: string }[] = [
  { id: 'home', label: 'Accueil' },
  { id: 'plan', label: 'Plan' },
  { id: 'sync', label: 'Synchro' },
  { id: 'profile', label: 'Profil' },
]

export type Navigation = {
  push: (screen: string) => void
  back: () => void
  replace: (screen: string) => void
}

export const NavigationContext = createContext<Navigation>({ push: () => {}, back: () => {}, replace: () => {} })

export const useNavigation = () => useContext(NavigationContext)
