import { useEffect, useId, useState } from 'react'
import { ApiError } from '../data/http'
import { checkChrono, createGoal, generate, readGoalForm, type ChronoOut } from '../data/plans'
import { useResource } from '../data/useResource'
import { usePlanState } from '../plan/usePlanState'
import { DAYS, type Day } from '../days'
import { dayMonthLong, dayMonthYear, pace, raceTime, todayIso } from '../format'
import { GOAL_DISTANCES } from '../plan/names'
import { useNavigation } from '../shell/navigation'
import BackLink from '../ui/BackLink'
import { DayChoice, DayToggles } from '../ui/DayChips'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'
import Spoken from '../ui/Spoken'
import TextArea from '../ui/TextArea'

type Props = { onBack: () => void; backLabel: string }

function Select({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: number
  options: { value: number; label: string }[]
  onChange: (value: number) => void
}) {
  const id = useId()
  return (
    <div className="field field--inline">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      <select id={id} className="field__input" value={value} onChange={(e) => onChange(Number(e.target.value))}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  )
}

const range = (n: number, unit = '') =>
  Array.from({ length: n }, (_, i) => ({ value: i, label: `${String(i).padStart(2, '0')}${unit}` }))

// Plan › Nouvel Objectif (FR-4, UX-DR14): native selectors; the days and the long run
// come from the Profil and change it when changed here.
export default function NewGoal({ onBack, backLabel }: Props) {
  const { push, replace } = useNavigation()
  const form = useResource('goal-form', readGoalForm)
  const planState = usePlanState()
  const consult = planState.data?.suspended?.consult
  const [distance, setDistance] = useState(10000)
  const [hours, setHours] = useState(0)
  const [mins, setMins] = useState(50)
  const [secs, setSecs] = useState(0)
  const [target, setTarget] = useState('')
  const [race, setRace] = useState(true) // « C'est une épreuve » first (story 5.1)
  const [maxSessions, setMaxSessions] = useState(4)
  const [secondary, setSecondary] = useState('')
  const [days, setDays] = useState<Day[] | null>(null)
  const [longRun, setLongRun] = useState<Day | null>(null)
  const [chrono, setChrono] = useState<ChronoOut | null>(null)
  const [kept, setKept] = useState(false)
  // The Objectif already saved for these fields: a refused generation keeps it (FR-24).
  const [saved, setSaved] = useState<{ key: string; id: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const data = form.data
  const timeS = hours * 3600 + mins * 60 + secs

  useEffect(() => {
    // Without a validated Profil, the Profil coureur comes first (story 3.5).
    if (data && !data.profile_validated) replace('plan/runner-profile')
  }, [data, replace])

  useEffect(() => {
    if (!target || timeS <= 0) return
    let active = true
    const timer = setTimeout(() => {
      checkChrono({ distance_m: distance, time_s: timeS, target_day: target }).then(
        (answer) => {
          if (active) setChrono(answer)
        },
        () => {},
      )
    }, 400)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [distance, timeS, target])

  if (!data) return <BackLink to={backLabel} onBack={onBack} />

  const chosenDays = days ?? (data.available_days as Day[])
  const chosenLongRun = longRun ?? (data.long_run_day as Day | null)
  const profileChanges =
    (days !== null && [...days].sort().join() !== [...data.available_days].sort().join()) ||
    (longRun !== null && longRun !== data.long_run_day)
  const tooSoon = target !== '' && target < data.first_possible_day
  const reason = !target
    ? 'Choisis ta date cible.'
    : tooSoon
      ? 'Corrige la date pour continuer.'
      : timeS <= 0
        ? 'Indique ton chrono.'
        : chosenDays.length === 0
          ? 'Choisis au moins un jour.'
          : chosenDays.length < maxSessions
            ? `Choisis au moins ${maxSessions} jours disponibles pour ${maxSessions} séances par semaine.`
            : chosenLongRun === null || !chosenDays.includes(chosenLongRun)
              ? 'Choisis le jour de ta sortie longue parmi tes jours.'
              : undefined

  const fields = JSON.stringify([race, distance, timeS, target, maxSessions, secondary, chosenDays, chosenLongRun])

  async function create() {
    setBusy(true)
    setError(null)
    try {
      let id = saved?.key === fields ? saved.id : null
      if (id === null) {
        const created = await createGoal({
          distance_m: distance,
          time_s: timeS,
          target_day: target,
          race,
          max_sessions_per_week: maxSessions,
          secondary: secondary
            .split('\n')
            .map((s) => s.trim())
            .filter(Boolean)
            .slice(0, 5),
          available_days: profileChanges ? chosenDays : null,
          long_run_day: profileChanges ? chosenLongRun : null,
        })
        id = created.goal.id
        setSaved({ key: fields, id })
      }
      const started = await generate(id)
      replace(`generating:${started.plan_id}`)
    } catch (e) {
      if (e instanceof ApiError && e.code === 'PROFILE_NOT_VALIDATED') push('plan/runner-profile')
      setError(
        e instanceof ApiError && e.detail
          ? e.detail
          : e instanceof ApiError && e.network
            ? 'Pas de réseau : rien n’a été envoyé.'
            : 'Le serveur n’a pas pu créer ton Plan : réessaie.',
      )
    } finally {
      setBusy(false)
    }
  }

  const alert = chrono?.alert && !kept
  const weeks = target && !tooSoon ? Math.round((Date.parse(`${target}T12:00:00`) - Date.parse(`${todayIso()}T12:00:00`)) / (7 * 86400000)) : null
  const average = timeS > 0 ? pace(Math.round(timeS / (distance / 1000))) : null
  return (
    <>
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>Nouvel objectif</ScreenTitle>
        <p className="meta">Ton plan ira jusqu’à la date de ton objectif.</p>
      </div>
      {consult && (
        <p className="banner banner--warning" role="note">
          <span aria-hidden="true">⚠️ </span>
          {consult}
        </p>
      )}

      <section className="section" aria-labelledby="goal-part">
        <h2 id="goal-part" className="section-label">
          Ton objectif
        </h2>
        <Select
          label="Distance"
          value={distance}
          options={GOAL_DISTANCES.map((d) => ({ value: d.metres, label: d.label }))}
          onChange={(value) => {
            setDistance(value)
            setKept(false)
          }}
        />

        <fieldset className="field">
          <legend className="field__label">Chrono visé</legend>
          <div className="inline-fields">
            <Select label="Heures" value={hours} options={range(10, ' h')} onChange={setHours} />
            <Select label="Minutes" value={mins} options={range(60, ' min')} onChange={setMins} />
            <Select label="Secondes" value={secs} options={range(60, ' s')} onChange={setSecs} />
          </div>
          {average && (
            <p className="field__help">
              Soit <Spoken said={average} /> de moyenne.
            </p>
          )}
        </fieldset>

        {alert && chrono && (
          <>
            <p className="banner banner--warning" role="status">
              <b>
                <span aria-hidden="true">⚠️ </span>Chrono jugé réaliste : <Spoken said={raceTime(chrono.realistic_time_s!)} />
              </b>
              {chrono.reason ? ` — ${chrono.reason}` : ''} {chrono.limits}
            </p>
            <button type="button" className="button-text button-text--start" onClick={() => setKept(true)}>
              Garder mon chrono
            </button>
          </>
        )}

        <fieldset className="field">
          <legend className="visually-hidden">Type d’objectif</legend>
          <div className="chips" role="radiogroup" aria-label="Type d’objectif">
            <button type="button" role="radio" aria-checked={race} className={`day-chip day-chip--wide${race ? ' day-chip--on' : ''}`} onClick={() => setRace(true)}>
              <span>C’est une épreuve</span>
            </button>
            <button type="button" role="radio" aria-checked={!race} className={`day-chip day-chip--wide${!race ? ' day-chip--on' : ''}`} onClick={() => setRace(false)}>
              <span>Date cible</span>
            </button>
          </div>
          <p className="field__help">{race ? 'Ton plan finira par un affûtage.' : 'Ton plan finira au plus tard ce jour-là, sans affûtage.'}</p>
        </fieldset>

        <div className="field">
          <label className="field__label" htmlFor="target-day">
            Date
          </label>
          <input
            id="target-day"
            className="field__input"
            type="date"
            min={data.first_possible_day}
            value={target}
            aria-invalid={tooSoon ? 'true' : undefined}
            aria-describedby="target-note"
            onChange={(e) => {
              setTarget(e.target.value)
              setKept(false)
            }}
          />
          <p id="target-note" className={tooSoon ? 'field__error' : 'field__help'}>
            {tooSoon && <span className="visually-hidden">Erreur : </span>}
            {tooSoon
              ? `Trop proche : il faut au moins 4 semaines de plan. Choisis une date à partir du ${dayMonthLong(data.first_possible_day)}.`
              : weeks !== null
                ? `${weeks} semaines de préparation.`
                : `Au moins 4 semaines : à partir du ${dayMonthYear(data.first_possible_day)}.`}
          </p>
        </div>
      </section>

      <section className="section" aria-labelledby="week-part">
        <h2 id="week-part" className="section-label">
          Ta semaine
        </h2>
        <Select
          label="Jours de course par semaine"
          value={maxSessions}
          options={[1, 2, 3, 4, 5, 6, 7].map((n) => ({ value: n, label: String(n) }))}
          onChange={setMaxSessions}
        />
        <p className="field__help">{`${maxSessions} séance${maxSessions > 1 ? 's' : ''} chaque semaine ; une de moins pour une semaine allégée ou l’affûtage.`}</p>
        <DayToggles
          label="Jours disponibles"
          help="Repris de ton Profil coureur : changer ici le change aussi là-bas."
          selected={chosenDays}
          onChange={(next) => setDays(DAYS.filter((d) => next.includes(d)))}
        />
        <DayChoice
          label="Jour de la sortie longue"
          help="Repris de ton Profil coureur."
          selected={chosenLongRun}
          allowed={chosenDays}
          onChange={(day) => setLongRun(day)}
        />
        {profileChanges && <p className="meta">Ces jours modifieront aussi ton Profil coureur.</p>}
      </section>

      <section className="section" aria-labelledby="secondary-part">
        <h2 id="secondary-part" className="section-label">
          Objectifs secondaires
        </h2>
        <TextArea
          label="Facultatif, en texte libre"
          help="Pris en compte pour construire ton plan."
          value={secondary}
          maxLength={500}
          onChange={setSecondary}
        />
      </section>

      {error && (
        <p className="banner banner--warning" role="alert">
          {error}
        </p>
      )}
      <PrimaryButton onPress={create} busy={busy} disabledReason={reason}>
        {busy ? 'Création…' : 'Créer mon plan'}
      </PrimaryButton>
    </>
  )
}
