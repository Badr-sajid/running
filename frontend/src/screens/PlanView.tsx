import { useRef, useState } from 'react'
import { ApiError } from '../data/http'
import {
  abandonPlan,
  acceptPlan,
  readPlan,
  refusePlan,
  regeneratePlan,
  requestRevision,
  stopPlan,
  type PlanOut,
  type WeekOut,
} from '../data/plans'
import { useSync } from '../data/sync'
import { useResource } from '../data/useResource'
import { dayMonth, dayMonthYearLong, distanceName, km, pace, raceTime, todayIso } from '../format'
import Impediment from '../plan/Impediment'
import { METHOD_NAMES, USAGE_RULE } from '../plan/names'
import ModifySheet from '../plan/ModifySheet'
import { StateBadge, TypeChip } from '../plan/SeanceParts'
import { useNavigation } from '../shell/navigation'
import BackLink from '../ui/BackLink'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'
import SecondaryButton from '../ui/SecondaryButton'
import Spoken from '../ui/Spoken'
import InstructionSheet from './InstructionSheet'

type Props = { planId: string; onBack: () => void; backLabel: string }

const failure = (e: unknown, fallback: string) =>
  e instanceof ApiError && e.detail
    ? e.detail
    : e instanceof ApiError && e.network
      ? 'Pas de réseau : rien n’a été enregistré.'
      : fallback

function Week({
  week,
  index,
  open,
  proposed,
  onToggle,
}: {
  week: WeekOut
  index: number
  open: boolean
  proposed: boolean
  onToggle: () => void
}) {
  const { push } = useNavigation()
  const id = `week-${week.monday}`
  const today = todayIso()
  const range = weekRange(week.monday)
  const rows = [
    ...week.workouts.map((w) => ({ day: w.day, workout: w, free: null })),
    ...(week.free_runs ?? []).map((r) => ({ day: r.day, workout: null, free: r })),
  ].sort((a, b) => a.day.localeCompare(b.day))
  return (
    <li className="week-section">
      <button type="button" className="week-section__head" aria-expanded={open} aria-controls={id} onClick={onToggle}>
        <span className="week-section__title">
          <span>
            Semaine {index + 1} <small>{range}</small>
          </span>
          {week.current && <span className="badge">cette semaine</span>}
          {week.light && <span className="badge">allégée</span>}
          {week.taper && <span className="badge">affûtage</span>}
          {week.recovery && <span className="badge">reprise</span>}
        </span>
        <span className="week-section__volume">
          <b>{km(week.distance_m)}</b>
          <span className={`caret${open ? ' caret--open' : ''}`} aria-hidden="true" />
        </span>
      </button>
      {open && (
        <ul id={id} className="week-section__rows">
          {rows.map(({ day, workout: w, free: r }) => (
            <li key={w?.id ?? r!.icu_activity_id}>
              <button
                type="button"
                className="session-row"
                onClick={() => push(w ? `workout:${w.id}` : `run:${r!.icu_activity_id}`)}
              >
                <span className="session-row__day">
                  {shortWeekday(day)}
                  <b>{Number(day.slice(8, 10))}</b>
                </span>
                <span className="session-row__main">
                  {w ? w.name : 'Course libre'}
                  <small>
                    {w ? (
                      <>
                        {km(w.distance_m)}
                        {w.target_pace ? (
                          <>
                            {' · '}
                            <Spoken said={pace(w.target_pace.display_s_per_km)} />
                          </>
                        ) : w.target_hr_high ? (
                          ` · ${w.target_hr_low ? `${w.target_hr_low}–` : '< '}${w.target_hr_high} bpm`
                        ) : null}
                        {day === today && w.status === 'planned' ? ' · aujourd’hui' : null}
                      </>
                    ) : r!.feeling_pending ? (
                      'Ressenti à donner'
                    ) : r!.distance_m !== null ? (
                      km(r!.distance_m)
                    ) : null}
                  </small>
                  {w?.cap_warning && (
                    <span className="cap-warning">
                      <span aria-hidden="true">⚠️ </span>
                      {w.cap_warning}
                    </span>
                  )}
                </span>
                {w ? (
                  proposed ? (
                    <TypeChip kind={w.kind} />
                  ) : w.kind === 'race' ? (
                    <span className="badge">Épreuve</span>
                  ) : (
                    <StateBadge status={w.status} isToday={day === today} />
                  )
                ) : (
                  <span className="badge">Course libre</span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}

function weekRange(monday: string): string {
  const sunday = new Date(`${monday}T12:00:00`)
  sunday.setDate(sunday.getDate() + 6)
  const end = todayIso(sunday)
  return `${end.slice(5, 7) === monday.slice(5, 7) ? Number(monday.slice(8, 10)) : dayMonth(monday)}–${dayMonth(end)}`
}

// A proposed Plan shows its first weeks, then the rest on demand (key mockup).
const FIRST_WEEKS = 6
// A sync takes 30 s at most (NFR9).
const STOP_WAIT_MS = 30_000

const shortWeekday = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString('fr-FR', { weekday: 'short' })

// Relire le Plan proposé (FR-5, FR-6, UX-DR18, UX-DR19), and the Plan actuel (UX-DR22).
export default function PlanView({ planId, onBack, backLabel }: Props) {
  const { push, replace } = useNavigation()
  const { refreshed } = useSync()
  const plan = useResource(`plan:${planId}`, () => readPlan(planId))
  const data = plan.data
  const current = data?.weeks.find((w) => w.current)?.monday
  const [opened, setOpened] = useState<Set<string> | null>(null)
  const [more, setMore] = useState(false)
  const [allWeeks, setAllWeeks] = useState(false)
  const [sheet, setSheet] = useState(false)
  const [confirm, setConfirm] = useState<'replace' | 'stop' | null>(null)
  const [modifying, setModifying] = useState(false)
  const [asked, setAsked] = useState<string[]>([])
  const [tooLate, setTooLate] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const refuseButton = useRef<HTMLDivElement>(null)

  if (!data) return <BackLink to={backLabel} onBack={onBack} />
  const first = data.status === 'active' ? current : data.weeks[0]?.monday
  const open = opened ?? new Set(first && data.status !== 'suspended' ? [first] : [])

  async function act(run: () => Promise<unknown>, fallback: string) {
    setBusy(true)
    setError(null)
    try {
      await run()
    } catch (e) {
      setError(failure(e, fallback))
    } finally {
      setBusy(false)
    }
  }

  const accept = (replaceActive: boolean) =>
    act(async () => {
      try {
        plan.replace(await acceptPlan(planId, replaceActive))
        setConfirm(null)
      } catch (e) {
        if (e instanceof ApiError && e.code === 'ACTIVE_PLAN_CONFIRM') setConfirm('replace')
        else if (e instanceof ApiError && e.code === 'PLAN_STALE') plan.reload()
        else throw e
      }
    }, 'Le serveur n’a pas validé le plan : rien n’a changé.')

  const regenerate = () =>
    act(async () => {
      const started = await regeneratePlan(planId)
      replace(`generating:${started.plan_id}`)
    }, 'Rien n’a démarré : réessaie dans un instant.')

  const stop = () =>
    act(async () => {
      // The last runs first, so today's counts for this Plan (story 3.15); without an
      // answer of intervals.icu the Plan stops anyway.
      if (data.status === 'active') await refreshed(STOP_WAIT_MS)
      plan.replace(await stopPlan(planId))
      setConfirm(null)
    }, 'Rien n’a été enregistré : ton Plan reste actif.')

  const proposed = data.status === 'proposed'
  const revising = proposed && Boolean(data.revises_id)
  const revise = () =>
    act(async () => {
      try {
        const started = await requestRevision()
        push(started.status === 'proposed' ? `plan-view:${started.plan_id}` : `generating:${started.plan_id}`)
      } catch (e) {
        // Too late after a break (story 7.7): why, and the two ways out.
        if (e instanceof ApiError && e.code === 'RECOVERY_TOO_LATE') setTooLate(e.detail)
        else throw e
      }
    }, 'Rien n’a démarré : réessaie dans un instant.')
  return (
    <>
      {proposed && <span className="no-tabs" hidden />}
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>
          {revising ? (data.resuming ? 'Reprise du plan' : 'Révision du plan') : proposed ? 'Ton plan est prêt' : data.status === 'active' ? 'Plan actuel' : data.status === 'suspended' ? 'Plan en pause' : 'Plan'}
        </ScreenTitle>
        <p className="meta">
          {distanceName(data.goal.distance_m)} · {dayMonthYearLong(data.goal.target_day)} ·{' '}
          <Spoken said={raceTime(data.goal.time_s)} />
          {proposed
            ? ` · ${data.weeks.length} semaines · ${data.goal.max_sessions_per_week} séances par semaine`
            : ` · Méthode ${METHOD_NAMES[data.method ?? ''] ?? data.method}`}
          {!proposed && data.weeks.some((w) => w.current && w.recovery) ? ' · Mode Reprise' : ''}
        </p>
      </div>

      {data.status === 'active' && confirm !== 'stop' && (
        <div className="stack-10">
          <div className="button-pair">
            <Impediment onChanged={plan.reload} onStop={() => setConfirm('stop')} />
            <SecondaryButton onPress={() => (setModifying(true), setAsked([]))}>Modifier</SecondaryButton>
          </div>
          <button type="button" className="button-text" onClick={revise}>
            Revoir le plan
          </button>
          {asked.map((note) => (
            <p key={note} className="meta" role="status">
              {note}
            </p>
          ))}
        </div>
      )}
      {modifying && (
        <ModifySheet
          plan={data}
          onClose={() => setModifying(false)}
          onChanged={(notes) => {
            setModifying(false)
            setAsked(notes)
            plan.reload()
          }}
        />
      )}

      {proposed && <Summary data={data} more={more} onMore={() => setMore(!more)} />}

      {proposed && <h2 className="section-label">Semaine par semaine</h2>}
      <ul className="week-stack">
        {(proposed && !allWeeks ? data.weeks.slice(0, FIRST_WEEKS) : data.weeks).map((w, i) => (
          <Week
            key={w.monday}
            week={w}
            index={i}
            proposed={proposed}
            open={open.has(w.monday)}
            onToggle={() => {
              const next = new Set(open)
              if (next.has(w.monday)) next.delete(w.monday)
              else next.add(w.monday)
              setOpened(next)
            }}
          />
        ))}
      </ul>
      {proposed && !allWeeks && data.weeks.length > FIRST_WEEKS && (
        <button type="button" className="button-text" onClick={() => setAllWeeks(true)}>
          … jusqu’à la semaine {data.weeks.length} · {weekRange(data.weeks[data.weeks.length - 1].monday)}
        </button>
      )}

      {error && (
        <p className="banner banner--warning" role="alert">
          {error}
        </p>
      )}

      {tooLate && (
        <div className="action-bar" role="alert">
          <p className="banner banner--warning">{tooLate}</p>
          <PrimaryButton onPress={() => push('goal')}>Nouvel objectif</PrimaryButton>
          <SecondaryButton
            onPress={() => {
              setTooLate(null)
              setConfirm('stop')
            }}
          >
            Arrêter le plan
          </SecondaryButton>
        </div>
      )}

      {revising && data.not_kept.length > 0 && (
        <p className="banner banner--warning" role="note">
          Séances modifiées à la main non conservées : {data.not_kept.join(', ')}.
        </p>
      )}

      {proposed && (
        <div className="action-bar">
          {data.stale ? (
            <>
              <p className="banner banner--warning">{data.stale.message}</p>
              <PrimaryButton onPress={regenerate} busy={busy}>
                Régénérer
              </PrimaryButton>
            </>
          ) : confirm === 'replace' ? (
            <>
              <p className="body">Ton Plan actuel sera annulé et ses séances à venir retirées de ta montre.</p>
              <PrimaryButton onPress={() => accept(true)} busy={busy}>
                Remplacer mon plan actuel
              </PrimaryButton>
              <SecondaryButton onPress={() => setConfirm(null)}>Annuler</SecondaryButton>
            </>
          ) : (
            <>
              <p className="meta">{USAGE_RULE}</p>
              <PrimaryButton onPress={() => accept(false)} busy={busy}>
                Valider le plan
              </PrimaryButton>
              <div ref={refuseButton}>
                <SecondaryButton onPress={() => setSheet(true)}>Refuser</SecondaryButton>
              </div>
              {revising && (
                <SecondaryButton
                  onPress={() =>
                    act(async () => {
                      await abandonPlan(planId)
                      onBack()
                    }, 'Rien n’a été enregistré : réessaie.')
                  }
                >
                  {data.resuming ? 'Ne pas reprendre maintenant' : 'Garder mon plan actuel'}
                </SecondaryButton>
              )}
              <button type="button" className="button-text" onClick={onBack}>
                Décider plus tard
              </button>
            </>
          )}
        </div>
      )}

      {data.status === 'suspended' &&
        (confirm === 'stop' ? (
          <div className="action-bar">
            <p className="body">Ton Plan sera annulé et son bilan calculé.</p>
            <PrimaryButton onPress={stop} busy={busy}>
              Arrêter le plan
            </PrimaryButton>
            <SecondaryButton onPress={() => setConfirm(null)}>Annuler</SecondaryButton>
          </div>
        ) : (
          <div className="action-bar">
            <PrimaryButton onPress={revise} busy={busy}>
              Reprendre
            </PrimaryButton>
            <SecondaryButton onPress={() => push('goal')}>Nouvel objectif</SecondaryButton>
            <SecondaryButton onPress={() => setConfirm('stop')}>Arrêter le plan</SecondaryButton>
          </div>
        ))}

      {data.status === 'active' &&
        (confirm === 'stop' ? (
          <div className="action-bar">
            <p className="body">Tes dernières courses sont récupérées, puis les séances à venir sont retirées de ta montre.</p>
            <PrimaryButton onPress={stop} busy={busy}>
              Arrêter le plan
            </PrimaryButton>
            <SecondaryButton onPress={() => setConfirm(null)}>Annuler</SecondaryButton>
          </div>
        ) : (
          <div className="stack-10">
            <p className="meta">{USAGE_RULE}</p>
            <SecondaryButton onPress={() => push('goal')}>Nouvel objectif</SecondaryButton>
            <SecondaryButton onPress={() => setConfirm('stop')}>Arrêter le plan</SecondaryButton>
          </div>
        ))}

      {sheet && (
        <InstructionSheet
          onClose={() => {
            setSheet(false)
            refuseButton.current?.querySelector('button')?.focus()
          }}
          onRegenerate={async (instruction) => {
            const started = await refusePlan(planId, instruction)
            replace(`generating:${started.plan_id}`)
          }}
          onAbandon={async () => {
            await abandonPlan(planId)
            onBack()
          }}
        />
      )}
    </>
  )
}

function Summary({ data, more, onMore }: { data: PlanOut; more: boolean; onMore: () => void }) {
  return (
    <section className="card method-card" aria-label="Méthode">
      <p className="method-card__name">
        <span>Méthode</span>
        <strong>{METHOD_NAMES[data.method ?? ''] ?? data.method}</strong>
      </p>
      {data.method_reason && (
        <p className="why-line">
          <b>Pourquoi cette méthode</b> — {data.method_reason}
        </p>
      )}
      {data.realistic_time_s !== null && (
        <p className="body">
          Allure de course : <Spoken said={pace(data.goal_pace.display_s_per_km)} />, celle du chrono réaliste (
          <Spoken said={raceTime(data.realistic_time_s)} />
          ).
        </p>
      )}
      <button type="button" className="button-text button-text--start" aria-expanded={more} onClick={onMore}>
        En savoir plus
      </button>
      {more && (
        <>
          {data.rationale && <p className="body">{data.rationale}</p>}
          {data.instructions.length > 0 && (
            <p className="meta">Tes consignes : {data.instructions.map((i) => `« ${i} »`).join(', ')}</p>
          )}
        </>
      )}
    </section>
  )
}
