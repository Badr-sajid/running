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
import { useResource } from '../data/useResource'
import { dayMonth, km, minutes, pace, raceTime, weekdayDayMonth } from '../format'
import AiEditSheet from '../plan/AiEditSheet'
import Impediment from '../plan/Impediment'
import { KIND_NAMES, METHOD_NAMES, STATUS_NAMES, USAGE_RULE } from '../plan/names'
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

function Week({ week, open, onToggle }: { week: WeekOut; open: boolean; onToggle: () => void }) {
  const { push } = useNavigation()
  const id = `week-${week.monday}`
  return (
    <li className="week">
      <button type="button" className="list-row" aria-expanded={open} aria-controls={id} onClick={onToggle}>
        <span className="list-row__label">
          Semaine du {dayMonth(week.monday)}
          {week.light && <span className="tag"> · allégée</span>}
          {week.taper && <span className="tag"> · affûtage</span>}
          {week.recovery && <span className="tag"> · reprise</span>}
          <span className="list-row__sub">
            {km(week.distance_m)} · <Spoken said={minutes(week.duration_s)} /> · {week.workouts.length} séances
          </span>
        </span>
        <span className="list-row__chevron" aria-hidden="true">
          {open ? '⌃' : '⌄'}
        </span>
      </button>
      {open && (
        <ul id={id} className="list list--nested">
          {week.workouts.map((w) => (
            <li key={w.id}>
              <button type="button" className="list-row" onClick={() => push(`workout:${w.id}`)}>
                <span className="list-row__label">
                  {weekdayDayMonth(w.day)} · {KIND_NAMES[w.kind]}
                  {STATUS_NAMES[w.status] && <span className="tag"> · {STATUS_NAMES[w.status]}</span>}
                  <span className="list-row__sub">{w.name}</span>
                  {w.cap_warning && (
                    <span className="cap-warning">
                      <span aria-hidden="true">⚠️ </span>
                      {w.cap_warning}
                    </span>
                  )}
                </span>
                <span className="list-row__chevron" aria-hidden="true">
                  ›
                </span>
              </button>
            </li>
          ))}
          {week.free_runs?.map((r) => (
            <li key={r.icu_activity_id}>
              <button type="button" className="list-row" onClick={() => push(`run:${r.icu_activity_id}`)}>
                <span className="list-row__label">
                  {weekdayDayMonth(r.day)} · Course libre
                  <span className="list-row__sub">
                    {r.feeling_pending ? 'Ressenti à donner' : r.distance_m !== null ? km(r.distance_m) : null}
                  </span>
                </span>
                <span className="list-row__chevron" aria-hidden="true">
                  ›
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}

// Relire le Plan proposé (FR-5, FR-6, UX-DR18, UX-DR19), and the Plan actuel (UX-DR22).
export default function PlanView({ planId, onBack, backLabel }: Props) {
  const { push, replace } = useNavigation()
  const plan = useResource(`plan:${planId}`, () => readPlan(planId))
  const data = plan.data
  const current = data?.weeks.find((w) => w.current)?.monday
  const [opened, setOpened] = useState<Set<string> | null>(null)
  const [more, setMore] = useState(false)
  const [sheet, setSheet] = useState(false)
  const [confirm, setConfirm] = useState<'replace' | 'stop' | null>(null)
  const [asking, setAsking] = useState(false)
  const [asked, setAsked] = useState<string | null>(null)
  const [tooLate, setTooLate] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const refuseButton = useRef<HTMLDivElement>(null)

  if (!data) return <BackLink to={backLabel} onBack={onBack} />
  const open = opened ?? new Set(data.status === 'active' && current ? [current] : [])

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
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>
          {revising ? (data.resuming ? 'Reprise du plan' : 'Révision du plan') : proposed ? 'Plan proposé' : data.status === 'active' ? 'Plan actuel' : data.status === 'suspended' ? 'Plan en pause' : 'Plan'}
        </ScreenTitle>
      </div>

      <Summary data={data} more={more} onMore={() => setMore(!more)} />

      <ul className="list">
        {data.weeks.map((w) => (
          <Week
            key={w.monday}
            week={w}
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
              <SecondaryButton onPress={onBack}>Décider plus tard</SecondaryButton>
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
            <p className="body">Tes dernières courses sont récupérées, puis les séances à venir sont retirées.</p>
            <PrimaryButton onPress={stop} busy={busy}>
              Arrêter le plan
            </PrimaryButton>
            <SecondaryButton onPress={() => setConfirm(null)}>Annuler</SecondaryButton>
          </div>
        ) : (
          <>
            <Impediment onChanged={plan.reload} onStop={() => setConfirm('stop')} />
            <SecondaryButton onPress={revise} busy={busy}>
              Revoir le plan
            </SecondaryButton>
            <SecondaryButton onPress={() => setAsking(true)}>Demander un changement à l’IA</SecondaryButton>
            {asked && (
              <p className="meta" role="status">
                {asked}
              </p>
            )}
            {asking && (
              <AiEditSheet
                onClose={(message) => {
                  setAsking(false)
                  setAsked(message)
                  plan.reload()
                }}
              />
            )}
            <p className="meta">{USAGE_RULE}</p>
            <SecondaryButton onPress={() => setConfirm('stop')}>Arrêter le plan</SecondaryButton>
          </>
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
    <section className="section" aria-label="Méthode">
      <p className="body">
        Méthode : <strong>{METHOD_NAMES[data.method ?? ''] ?? data.method}</strong>
      </p>
      {data.method_reason && <p className="meta">{data.method_reason}</p>}
      {data.realistic_time_s !== null && (
        <p className="body">
          Allure de course : <Spoken said={pace(data.goal_pace.display_s_per_km)} />, celle du chrono réaliste (
          <Spoken said={raceTime(data.realistic_time_s)} />
          ).
        </p>
      )}
      <button type="button" className="link-button" aria-expanded={more} onClick={onMore}>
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
