import type { Me } from '../me'
import { useSync } from '../data/sync'
import ScreenTitle from '../ui/ScreenTitle'
import SyncIndicator from '../ui/SyncIndicator'
import { usePullToRefresh } from '../usePullToRefresh'

export default function Home({ me }: { me: Me }) {
  const { refresh } = useSync()
  usePullToRefresh(refresh)
  return (
    <>
      <SyncIndicator />
      <ScreenTitle className="greeting">{`Salut ${me.first_name}`}</ScreenTitle>
    </>
  )
}
