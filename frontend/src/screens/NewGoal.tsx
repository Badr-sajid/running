import { useEffect, useId, useState } from 'react'
import { ApiError } from '../data/http'
import { checkChrono, createGoal, generate, readGoalForm, type ChronoOut } from '../data/plans'
import { useResource } from '../data/useResource'
import { usePlanState } from '../plan/usePlanState'
import { DAYS, type Day } from '../days'
import { dayMonthYear, distanceName, raceTime } from '../format'
import { GOAL_DISTANCES } from '../plan/names'
import { useNavigation } from '../shell/navigation'
import BackLink from '../ui/BackLink'
import { DayChoice, DayToggles } from '../ui/DayChips'
import PrimaryButton from '../ui/PrimaryButton'
import ScreenTitle from '../ui/ScreenTitle'
import SecondaryButton from '../ui/SecondaryButton'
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
      ? 'Ta date cible est trop proche.'
      : timeS <= 0
        ? 'Indique ton chrono.'
        : chosenDays.length === 0
          ? 'Choisis au moins un jour.'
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
  return (
    <>
      <div className="screen-header">
        <BackLink to={backLabel} onBack={onBack} />
        <ScreenTitle>Nouvel Objectif</ScreenTitle>
      </div>
      {consult && (
        <p className="banner banner--warning" role="note">
          {consult}
        </p>
      )}

      <fieldset className="field">
        <legend className="field__label">Type d’Objectif</legend>
        <label className="choice">
          <input type="radio" name="goal-kind" checked={race} onChange={() => setRace(true)} />
          C’est une épreuve
        </label>
        <label className="choice">
          <input type="radio" name="goal-kind" checked={!race} onChange={() => setRace(false)} />
          Date cible
        </label>
        <p className="field__help">
          {race
            ? 'Ton Plan finit par la Séance « Épreuve », le jour J.'
            : 'Ton Plan finit au plus tard ce jour-là, sans Séance spéciale.'}
        </p>
      </fieldset>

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
      </fieldset>

      <div className="field">
        <label className="field__label" htmlFor="target-day">
          {race ? 'Date de l’épreuve' : 'Date cible'}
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
          {`Au moins 4 semaines : première date possible le ${dayMonthYear(data.first_possible_day)}.`}
        </p>
      </div>

      {alert && chrono && (
        <div className="banner banner--warning" role="status">
          <p>
            <span aria-hidden="true">⚠️ </span>
            Chrono ambitieux : un chrono réaliste serait{' '}
            <Spoken said={raceTime(chrono.realistic_time_s!)} /> sur {distanceName(distance)}.
          </p>
          {chrono.reason && <p className="meta">{chrono.reason}</p>}
          <p className="meta">{chrono.limits}</p>
          <SecondaryButton onPress={() => setKept(true)}>Garder mon chrono</SecondaryButton>
        </div>
      )}

      <Select
        label="Séances par semaine, au plus"
        value={maxSessions}
        options={[1, 2, 3, 4, 5, 6, 7].map((n) => ({ value: n, label: String(n) }))}
        onChange={setMaxSessions}
      />

      <DayToggles
        label="Jours disponibles"
        selected={chosenDays}
        onChange={(next) => setDays(DAYS.filter((d) => next.includes(d)))}
      />
      <DayChoice
        label="Sortie longue"
        selected={chosenLongRun}
        allowed={chosenDays}
        onChange={(day) => setLongRun(day)}
      />
      {profileChanges && <p className="meta">Ces jours modifieront aussi ton Profil coureur.</p>}

      <TextArea
        label="Objectifs secondaires (facultatif)"
        help="Un par ligne, par exemple « ne pas me blesser »."
        value={secondary}
        maxLength={500}
        onChange={setSecondary}
      />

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
