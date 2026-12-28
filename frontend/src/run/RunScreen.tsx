import { readRuns } from '../data/feelings'
import { useResource } from '../data/useResource'
import { weekdayDayMonth } from '../format'
import BackLink from '../ui/BackLink'
import ScreenTitle from '../ui/ScreenTitle'
import RunResult from './RunResult'

type Props = { runId: string; onBack: () => void; backLabel: string }

// A Course on its own (story 4.12): a Course libre has no Séance to open it from.
export default function RunScreen({ runId, onBack, backLabel }: Props) {
  const runs = useResource('runs', readRuns)
  const item = runs.data?.runs.find((r) => r.icu_activity_id === runId)
  return (
    <>
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>{item?.workout_name ?? 'Course libre'}</ScreenTitle>
      </div>
      {item && <p className="meta">{weekdayDayMonth(item.started_at.slice(0, 10))}</p>}
      <RunResult runId={runId} />
    </>
  )
}
