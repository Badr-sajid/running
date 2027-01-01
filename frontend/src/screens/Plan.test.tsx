import { fireEvent, render, screen, within } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { getEditOptions, postAdvisedRevision, postProposalRefusal, postAbandon, postBackToPlan, postRevision, getInjury, postInjury, getJob, postAiEdit, getLastMinute, getPendingActions, getSick, getMoveOptions, getPlan, getPlanHistory, getPlanState, getReview, getRun, getRuns, getWorkout, postAcceptance, postCancellation, postConfirmation, postEdit, postEditPreview, postLastMinute, postLater, postMove, postSick, postRefusal, postStop, postSync } from '../api'
import App from '../App'
import type { DayOptionOut, EditOptionsOut, MoveOptionsOut, PendingProposalOut, PlanOut, WorkoutOut, WorkoutSummary } from '../api'
import { approxPace } from '../format'
import { answered, planState, refused, serve } from '../test/api'

const today: WorkoutSummary = {
  id: 'w1',
  day: '2026-12-29',
  kind: 'easy',
  name: 'Footing 8 km',
  purpose: 'Footing facile.',
  intensity_ref: 'Z2',
  distance_m: 8000,
  duration_s: 2760,
  status: 'planned',
}

const plan = (changes: Partial<PlanOut> = {}): PlanOut => ({
  id: 'p1',
  status: 'proposed',
  version: 1,
  step: 'guards',
  error_code: null,
  error_message: null,
  method: 'daniels',
  method_reason: '35 km par semaine : Daniels.',
  rationale: 'Progression douce.',
  goal: {
    id: 'g1',
    distance_m: 10000,
    time_s: 2700,
    target_day: '2027-01-31',
    max_sessions_per_week: 4,
    secondary: [],
    race: false,
  },
  goal_pace: { low_s_per_km: 267, high_s_per_km: 273, display_s_per_km: 270 },
  realistic_time_s: null,
  instructions: [],
  threshold_s_per_km: 265,
  weeks: [
    { monday: '2026-12-28', distance_m: 35000, duration_s: 11000, light: false, current: true, workouts: [today] },
    { monday: '2027-01-04', distance_m: 21000, duration_s: 7000, light: true, current: false, workouts: [] },
  ],
  stale: null,
  created_at: '2026-12-27T18:00:00Z',
  activated_at: null,
  ...changes,
})

async function openTab(name: string) {
  render(<App />)
  const tabs = within(await screen.findByRole('navigation', { name: 'Onglets' }))
  fireEvent.click(tabs.getByRole('button', { name: new RegExp(`^${name}`) }))
}

test('the approximate pace is read « environ … par kilomètre »', () => {
  expect(approxPace(340)).toEqual({ text: '≈ 5:40 /km', spoken: 'environ 5 minutes 40 par kilomètre' })
})

test('without a Plan, the Accueil offers « Définir un objectif »', async () => {
  serve('done')
  render(<App />)
  expect(await screen.findByRole('heading', { name: 'Pas de plan en cours' })).toBeDefined()
  expect(screen.getByRole('button', { name: 'Définir un objectif' })).toBeDefined()
})

test('an active Plan shows today’s Séance and the countdown', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(
    answered(
      planState({
        card: 'active',
        active: { plan_id: 'p1', target_day: '2027-01-31', days_to_goal: 35, today, next: null, week_done: 0, week_total: 0 },
      }),
    ),
  )
  render(<App />)
  expect(await screen.findByRole('heading', { name: 'Footing 8 km' })).toBeDefined()
  expect(screen.getByText('en attente de la course')).toBeDefined()
  expect(screen.getByText('J-35')).toBeDefined()
})

test('a proposed Plan is reviewed week by week, then accepted', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'p1' })))
  vi.mocked(getPlan).mockResolvedValue(answered(plan()))
  vi.mocked(postAcceptance).mockResolvedValue(answered(plan({ status: 'active' })))
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))

  expect(await screen.findByRole('heading', { name: 'Ton plan est prêt' })).toBeDefined()
  const week = screen.getByRole('button', { name: /Semaine 1/ })
  expect(week.getAttribute('aria-expanded')).toBe('true') // the first week opens to read
  expect(screen.getByText(/allégée/)).toBeDefined()
  expect(screen.getByRole('button', { name: /Footing 8 km/ })).toBeDefined()
  fireEvent.click(week)
  expect(week.getAttribute('aria-expanded')).toBe('false')
  expect(screen.getByRole('button', { name: 'Valider le plan' })).toBeDefined() // still in reach
  // The usage rule above the button, then on the Plan actuel (AR61).
  expect(screen.getByText('Malade ou blessé : passe par « Empêchement », ton plan s’adapte.')).toBeDefined()

  fireEvent.click(screen.getByRole('button', { name: 'Valider le plan' }))
  expect(await screen.findByRole('heading', { name: 'Plan actuel' })).toBeDefined()
  expect(screen.getByRole('button', { name: 'Modifier' })).toBeDefined()
  expect(screen.getByText('Malade ou blessé : passe par « Empêchement », ton plan s’adapte.')).toBeDefined()
  expect(postAcceptance).toHaveBeenCalledWith(expect.objectContaining({ body: { replace_active: false } }))
})

test('a Plan no longer up to date says why and offers « Régénérer » only', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'p1' })))
  vi.mocked(getPlan).mockResolvedValue(
    answered(plan({ stale: { code: 'PAST_SESSION', message: 'Sa première Séance est passée.' } })),
  )
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))
  expect(await screen.findByText('Sa première Séance est passée.')).toBeDefined()
  expect(screen.getByRole('button', { name: 'Régénérer' })).toBeDefined()
  expect(screen.queryByRole('button', { name: 'Valider le plan' })).toBeNull()
})

test('the Consigne sheet keeps « Régénérer » disabled while empty', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'p1' })))
  vi.mocked(getPlan).mockResolvedValue(answered(plan()))
  vi.mocked(postRefusal).mockResolvedValue(answered({ plan_id: 'p2', job_id: 3, status: 'generating' }))
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Refuser' }))

  const regenerate = screen.getByRole('button', { name: 'Régénérer' })
  expect(regenerate.getAttribute('aria-disabled')).toBe('true')
  fireEvent.change(screen.getByLabelText('Ta consigne'), { target: { value: 'moins de volume en semaine 3' } })
  fireEvent.click(screen.getByRole('button', { name: 'Régénérer' }))
  expect(postRefusal).toHaveBeenCalledWith(
    expect.objectContaining({ body: { instruction: 'moins de volume en semaine 3' } }),
  )
})

test('a heart-rate Bloc shows its approximate pace with « ≈ »', async () => {
  serve('done')
  const detail: WorkoutOut = {
    ...today,
    plan_id: 'p1',
    sensations: 'Facile : tu dois pouvoir parler en phrases complètes.',
    justification: null,
    is_today: false,
    is_past: false,
    run_id: null,
    can_cancel: false,
    can_edit: false,
    cancel_reason: null,
    blocks: [
      {
        repeat: null,
        steps: [
          {
            kind: 'active',
            duration_s: null,
            distance_m: 8000,
            pace: null,
            hr_first_zone: 1,
            hr_last_zone: 2,
            hr_low_bpm: 0,
            hr_high_bpm: 150,
            approx_pace: { low_s_per_km: 330, high_s_per_km: 350, display_s_per_km: 340 },
          },
        ],
      },
    ],
  }
  vi.mocked(getPlanState).mockResolvedValue(
    answered(
      planState({
        card: 'active',
        active: { plan_id: 'p1', target_day: '2027-01-31', days_to_goal: 35, today, next: null, week_done: 0, week_total: 0 },
      }),
    ),
  )
  vi.mocked(getWorkout).mockResolvedValue(answered(detail))
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Voir le détail' }))
  expect(await screen.findByText('environ 5 minutes 40 par kilomètre')).toBeDefined()
  expect(screen.getByText('≈ 5:40 /km')).toBeDefined()
  expect(screen.queryByText(/Mes notes/)).toBeNull()
})

test('a Plan gone to its end says « Plan terminé » and offers a new goal', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(
    answered(planState({ card: 'stopped', stopped_plan_id: 'p1', stopped_finished: true })),
  )
  render(<App />)
  expect(await screen.findByText('Plan terminé')).toBeDefined()
  expect(screen.getByRole('button', { name: 'Définir un objectif' })).toBeDefined()
})

test('a missed Séance carries a neutral word, no reproach', async () => {
  serve('done')
  const missed: WorkoutOut = {
    ...today,
    status: 'missed',
    plan_id: 'p1',
    sensations: 'Facile.',
    justification: null,
    is_today: false,
    is_past: true,
    run_id: null,
    can_cancel: false,
    can_edit: false,
    cancel_reason: null,
    blocks: [],
  }
  vi.mocked(getPlanState).mockResolvedValue(
    answered(
      planState({
        card: 'active',
        active: { plan_id: 'p1', target_day: '2027-01-31', days_to_goal: 35, today: missed, next: null, week_done: 0, week_total: 0 },
      }),
    ),
  )
  vi.mocked(getWorkout).mockResolvedValue(answered(missed))
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Voir le détail' }))
  expect(await screen.findByText('manquée')).toBeDefined()
})

test('a Séance past its cap carries ⚠️ and the gap in one line', async () => {
  serve('done')
  const long: WorkoutSummary = { ...today, cap_warning: '16 km : +33 % sur ta plus longue course récente (13,2 km au plus).' }
  vi.mocked(getPlanState).mockResolvedValue(
    answered(
      planState({
        card: 'active',
        active: { plan_id: 'p1', target_day: '2027-01-31', days_to_goal: 35, today: long, next: null, week_done: 0, week_total: 0 },
      }),
    ),
  )
  render(<App />)
  expect(await screen.findByText(/\+33 % sur ta plus longue course récente/)).toBeDefined()
  expect(screen.queryByRole('button', { name: /Réduire|Appliquer/ })).toBeNull()
})

const toCome = (changes: Partial<WorkoutOut> = {}): WorkoutOut => ({
  ...today,
  plan_id: 'p1',
  sensations: 'Facile.',
  justification: null,
  is_today: true,
  is_past: false,
  run_id: null,
  can_cancel: true,
  can_edit: true,
  cancel_reason: null,
  blocks: [],
  ...changes,
})

async function openToCome(detail: WorkoutOut) {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(
    answered(
      planState({
        card: 'active',
        active: { plan_id: 'p1', target_day: '2027-01-31', days_to_goal: 35, today, next: null, week_done: 0, week_total: 0 },
      }),
    ),
  )
  vi.mocked(getWorkout).mockResolvedValue(answered(detail))
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Voir le détail' }))
}

test('cancelling a Séance asks once, naming it, then shows it cancelled', async () => {
  await openToCome(toCome({ is_today: false }))
  fireEvent.click(await screen.findByRole('button', { name: 'Annuler la séance' }))
  expect(screen.getByText(/Annuler « Footing 8 km » \?/)).toBeDefined()

  vi.mocked(postCancellation).mockResolvedValue(
    answered(toCome({ status: 'cancelled', can_cancel: false, can_edit: false, is_today: false, cancel_reason: 'Annulée par toi.' })),
  )
  fireEvent.click(screen.getByRole('button', { name: 'Annuler la séance' }))
  expect(postCancellation).toHaveBeenCalledWith(expect.objectContaining({ path: { workout_id: 'w1' } }))
  expect(await screen.findByText('Annulée par toi.')).toBeDefined()
  expect(screen.queryByRole('button', { name: 'Annuler la séance' })).toBeNull()
})

const none = { blocking: [], warnings: [], infos: [] }
const option = (day: string, changes: Partial<DayOptionOut> = {}): DayOptionOut => ({
  day,
  state: 'possible',
  reason: null,
  judged: none,
  ...changes,
})
const week = (changes: Partial<MoveOptionsOut> = {}): MoveOptionsOut => ({
  week: '2026-12-28',
  previous_week: null,
  next_week: '2027-01-04',
  days: [
    option('2026-12-28', { judged: { ...none, infos: ['Footing du 28/12 : jour non disponible.'] } }),
    option('2026-12-29', { state: 'current' }),
    option('2026-12-30', { judged: { ...none, blocking: ['Footing à 15 km : +25 % au lieu de 10 % max (13,2 km au plus).'] } }),
    option('2026-12-31', { state: 'disabled', reason: 'Déjà une Séance' }),
    option('2027-01-01'),
    option('2027-01-02', { state: 'disabled', reason: 'Déjà une Séance' }),
    option('2027-01-03', { state: 'disabled', reason: 'Déjà une Séance' }),
  ],
  ...changes,
})

// « Modifier » sits at the head of the Plan actuel: mode, then « Quelle séance ? ».
async function openModify(mode: string, detail: WorkoutOut) {
  await openCurrentPlan()
  vi.mocked(getWorkout).mockResolvedValue(answered(detail))
  fireEvent.click(screen.getByRole('button', { name: 'Modifier' }))
  fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: mode }))
  fireEvent.click(within(await screen.findByRole('dialog', { name: 'Quelle séance ?' })).getByRole('button', { name: /Footing 8 km/ }))
}

test('moving a Séance: the server judges each day, a safety cap blocks with its gap', async () => {
  vi.mocked(getMoveOptions).mockResolvedValue(answered(week()))
  await openModify('Déplacer', toCome())
  const days = await screen.findByRole('radiogroup', { name: 'Nouveau jour' })
  expect(within(days).getByRole('radio', { name: /31 décembre.*Déjà une Séance/ }).getAttribute('aria-disabled')).toBe('true')
  expect(screen.getByRole('button', { name: 'Semaine précédente' })).toHaveProperty('disabled', true)

  fireEvent.click(within(days).getByRole('radio', { name: /30 décembre/ }))
  expect(screen.getByText(/Footing à 15 km : \+25 %/)).toBeDefined()
  fireEvent.click(screen.getByRole('button', { name: 'Enregistrer' }))
  expect(postMove).not.toHaveBeenCalled()

  fireEvent.click(within(days).getByRole('radio', { name: /28 décembre/ }))
  expect(screen.getByText('Footing du 28/12 : jour non disponible.')).toBeDefined()
  vi.mocked(postMove).mockResolvedValue(
    answered({ workout: toCome({ day: '2026-12-28' }), judged: { ...none, infos: ['Footing du 28/12 : jour non disponible.'] } }),
  )
  fireEvent.click(screen.getByRole('button', { name: 'Enregistrer' }))
  expect(postMove).toHaveBeenCalledWith(expect.objectContaining({ body: { day: '2026-12-28' } }))
  expect(await screen.findByText('Séance déplacée. Elle part sur ta montre.')).toBeDefined()
})

test('the next week arrow asks the server for that week', async () => {
  vi.mocked(getMoveOptions).mockResolvedValue(answered(week()))
  await openModify('Déplacer', toCome())
  vi.mocked(getMoveOptions).mockResolvedValue(answered(week({ week: '2027-01-04', previous_week: '2026-12-28' })))
  fireEvent.click(await screen.findByRole('button', { name: 'Semaine suivante' }))
  expect(await screen.findByText(/semaine du 4 janv/)).toBeDefined()
  expect(getMoveOptions).toHaveBeenLastCalledWith(expect.objectContaining({ query: { week: '2027-01-04' } }))
})

const step = (changes = {}) => ({
  kind: 'active',
  duration_s: null,
  distance_m: 1000,
  pace: null,
  hr_first_zone: 2,
  hr_last_zone: 2,
  hr_low_bpm: 130,
  hr_high_bpm: 145,
  approx_pace: null,
  ...changes,
})
const editOptions: EditOptionsOut = {
  kind: 'easy',
  ref: 'Z2',
  volume_amount: 8000,
  volume_unit: 'm',
  kinds: [
    { kind: 'easy', refs: [{ ref: 'Z2', target: step() }] },
    {
      kind: 'threshold',
      refs: [{ ref: 'T', target: step({ pace: { low_s_per_km: 262, high_s_per_km: 268, display_s_per_km: 265 }, hr_first_zone: null, hr_last_zone: null, hr_low_bpm: null, hr_high_bpm: null }) }],
    },
  ],
}

test('editing by hand: a named intensity with its target, a rise over the cap refused live', async () => {
  vi.mocked(getEditOptions).mockResolvedValue(answered(editOptions))
  await openModify('Modifier à la main', toCome())
  const type = await screen.findByRole('combobox', { name: 'Type' })
  fireEvent.change(type, { target: { value: 'threshold' } })
  expect(screen.getByRole('option', { name: /Seuil \(T\) · 4:25/ })).toBeDefined()
  fireEvent.change(type, { target: { value: 'easy' } })

  vi.mocked(postEditPreview).mockResolvedValue(
    answered({ name: 'Footing 16 km', distance_m: 16000, duration_s: 5600, judged: { blocking: ['Footing à 16 km : +33 % au lieu de 10 % max (13,2 km au plus).'], warnings: [], infos: [] } }),
  )
  fireEvent.change(screen.getByRole('spinbutton', { name: 'Distance (km)' }), { target: { value: '16' } })
  expect(await screen.findByText(/Footing à 16 km : \+33 %/)).toBeDefined()
  fireEvent.click(screen.getByRole('button', { name: 'Enregistrer sans l’IA' }))
  expect(postEdit).not.toHaveBeenCalled()

  vi.mocked(postEditPreview).mockResolvedValue(
    answered({ name: 'Footing 9 km', distance_m: 9000, duration_s: 3100, judged: { blocking: [], warnings: ['Semaine du 28/12 à 40 km : +14 % au lieu de 10 % max (38,5 km au plus).'], infos: [] } }),
  )
  fireEvent.change(screen.getByRole('spinbutton', { name: 'Distance (km)' }), { target: { value: '9' } })
  expect(await screen.findByText(/Semaine du 28\/12 à 40 km/)).toBeDefined()
  vi.mocked(postEdit).mockResolvedValue(
    answered({ workout: toCome({ name: 'Footing 9 km', distance_m: 9000 }), judged: { blocking: [], warnings: [], infos: [] } }),
  )
  fireEvent.click(screen.getByRole('button', { name: 'Enregistrer sans l’IA' }))
  expect(postEdit).toHaveBeenCalledWith(expect.objectContaining({ body: { kind: 'easy', ref: 'Z2', volume_amount: 9000, volume_unit: 'm' } }))
  expect(await screen.findByText('Séance modifiée. Elle part sur ta montre.')).toBeDefined()
})

test('editing by hand: the same change may be asked to the AI, which structures it', async () => {
  vi.mocked(getEditOptions).mockResolvedValue(answered(editOptions))
  await openModify('Modifier à la main', toCome())
  vi.mocked(postEditPreview).mockResolvedValue(
    answered({ name: 'Footing 9 km', distance_m: 9000, duration_s: 3100, judged: { blocking: [], warnings: [], infos: [] } }),
  )
  fireEvent.change(await screen.findByRole('spinbutton', { name: 'Distance (km)' }), { target: { value: '9' } })
  expect(await screen.findByText(/Sans l’IA, la structure de la séance reste/)).toBeDefined()
  fireEvent.click(screen.getByRole('button', { name: 'Faire avec l’IA' }))
  const asked = (await screen.findByRole('textbox', { name: /Ce que tu veux changer/ })) as HTMLTextAreaElement
  expect(asked.value).toMatch(/Footing 8 km\) : je veux : Footing en Zone 2, 9 km de travail\. Structure-la toi-même\./)
  expect(postEdit).not.toHaveBeenCalled()
})

const disruption = (changes: Partial<PendingProposalOut> = {}): PendingProposalOut => ({
  id: 'pr1',
  kind: 'disruption',
  subject: 'Footing 8 km du mardi 29',
  why: 'Empêchement de dernière minute : la Séance passe au mercredi 30, premier jour libre qui garde tes garde-fous.',
  changes: [
    { workout_id: 'w1', name: 'Footing 8 km', day: '2026-12-29', distance_m: 8000, after_name: 'Footing 8 km', after_day: '2026-12-30', after_distance_m: 8000 },
  ],
  expires_on: '2026-12-29',
  ends_on: null,
  digest: 'd1',
  auto_open: true,
  ...changes,
})

test('today’s Séance: « Dernière minute » names it, proposes, and applies only on Confirmer', async () => {
  await openToCome(toCome())
  expect(screen.queryByRole('button', { name: 'Annuler la séance' })).toBeNull()
  vi.mocked(getLastMinute).mockResolvedValue(answered({ workout: today, none_reason: null }))
  fireEvent.click(await screen.findByRole('button', { name: 'Empêchement' }))
  fireEvent.click(screen.getByRole('button', { name: 'Dernière minute' }))
  expect(await screen.findByRole('heading', { name: /Footing 8 km (d’aujourd’hui|du mardi 29 décembre) : annuler ou déplacer \?/ })).toBeDefined()

  vi.mocked(postLastMinute).mockResolvedValue(answered(disruption()))
  fireEvent.click(screen.getByRole('button', { name: 'Déplacer' }))
  const sheet = await screen.findByRole('dialog', { name: 'Footing 8 km du mardi 29' })
  expect(within(sheet).getByText(/passe au mercredi 30/)).toBeDefined()
  const touched = within(within(sheet).getByRole('list', { name: 'Séances touchées' }))
  expect(touched.getByText('mar. 29')).toBeDefined()
  expect(touched.getByText('mer. 30 · Footing 8 km')).toBeDefined()
  expect(within(sheet).getByText('Valable jusqu’à ce soir minuit.')).toBeDefined()
  expect(postConfirmation).not.toHaveBeenCalled()

  vi.mocked(postConfirmation).mockResolvedValue(answered({}))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Confirmer' }))
  expect(postConfirmation).toHaveBeenCalledWith(expect.objectContaining({ path: { proposal_id: 'pr1' }, body: { digest: 'd1' } }))
  expect(await screen.findByText(/ton Plan est modifié/)).toBeDefined()
})

test('a Plan changed since: the new proposal is shown before anything is applied', async () => {
  await openToCome(toCome())
  vi.mocked(getLastMinute).mockResolvedValue(answered({ workout: today, none_reason: null }))
  fireEvent.click(await screen.findByRole('button', { name: 'Empêchement' }))
  fireEvent.click(screen.getByRole('button', { name: 'Dernière minute' }))
  vi.mocked(postLastMinute).mockResolvedValue(answered(disruption()))
  fireEvent.click(await screen.findByRole('button', { name: 'Déplacer' }))
  const sheet = await screen.findByRole('dialog', { name: 'Footing 8 km du mardi 29' })
  vi.mocked(postConfirmation).mockResolvedValue(refused('PROPOSAL_STALE'))
  const fresh = disruption({ digest: 'd2', why: 'Empêchement de dernière minute : la Séance passe au vendredi 1, premier jour libre qui garde tes garde-fous.' })
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [fresh] }))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Confirmer' }))
  expect(await within(sheet).findByText('Ton Plan a changé : voici la proposition mise à jour.')).toBeDefined()
  expect(within(sheet).getByText(/passe au vendredi 1/)).toBeDefined()
})

test('« Décider plus tard »: no sheet by itself, the Accueil shows « Proposition en attente »', async () => {
  serve('done')
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [disruption({ auto_open: false })] }))
  render(<App />)
  expect(await screen.findByText('Proposition en attente')).toBeDefined()
  expect(screen.queryByRole('dialog')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: /Footing 8 km du mardi 29/ }))
  const sheet = await screen.findByRole('dialog')
  vi.mocked(postLater).mockResolvedValue(answered({}))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Décider plus tard' }))
  expect(postLater).toHaveBeenCalled()
})

test('an open proposal opens by itself once nothing else waits', async () => {
  serve('done')
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [disruption()] }))
  render(<App />)
  const sheet = await screen.findByRole('dialog')
  expect(within(sheet).getByText('Footing 8 km du mardi 29')).toBeDefined()
})

test('« Malade »: the alarm signs come before the buttons, then today’s Séance is asked about', async () => {
  await openToCome(toCome())
  vi.mocked(getSick).mockResolvedValue(answered({ alarm_signs: 'Consulte un médecin sans attendre en cas de douleur dans la poitrine.', today }))
  fireEvent.click(await screen.findByRole('button', { name: 'Empêchement' }))
  fireEvent.click(screen.getByRole('button', { name: 'Malade' }))
  const signs = await screen.findByText(/Consulte un médecin/)
  const yes = screen.getByRole('button', { name: 'Oui' })
  expect(signs.compareDocumentPosition(yes) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()

  fireEvent.click(screen.getByRole('button', { name: 'Non' }))
  expect(await screen.findByRole('heading', { name: 'Footing 8 km d’aujourd’hui : la raccourcir ou l’annuler ?' })).toBeDefined()
  vi.mocked(postSick).mockResolvedValue(
    answered(
      disruption({
        subject: 'Malade depuis le mardi 29',
        why: 'Symptômes au-dessus du cou seulement : ta Séance du jour devient un footing raccourci d’un tiers, puis endurance seule jusqu’au samedi 2. Retour à la normale le dimanche 3.',
        ends_on: '2027-01-02',
        changes: [{ workout_id: 'w1', name: 'Footing 8 km', day: '2026-12-29', distance_m: 8000, after_name: 'Footing 5,4 km', after_day: '2026-12-29', after_distance_m: 5400 }],
      }),
    ),
  )
  fireEvent.click(screen.getByRole('button', { name: 'La raccourcir' }))
  expect(postSick).toHaveBeenCalledWith(expect.objectContaining({ body: { fever: false, today_choice: 'shorten' } }))
  const sheet = await screen.findByRole('dialog', { name: 'Malade depuis le mardi 29' })
  expect(within(sheet).getByText('Jusqu’au samedi 2 janvier.')).toBeDefined()
  expect(within(sheet).getByText('Footing 5,4 km')).toBeDefined()
})

test('a run arrived first: the cancellation is refused and the screen updates', async () => {
  await openToCome(toCome({ is_today: false }))
  fireEvent.click(await screen.findByRole('button', { name: 'Annuler la séance' }))
  vi.mocked(postCancellation).mockResolvedValue(refused('WORKOUT_NOT_CANCELLABLE'))
  vi.mocked(getWorkout).mockResolvedValue(answered(toCome({ status: 'done', can_cancel: false, is_today: false })))
  fireEvent.click(screen.getByRole('button', { name: 'Annuler la séance' }))
  expect(await screen.findByRole('alert')).toBeDefined()
  expect(await screen.findByText('✓ réalisée')).toBeDefined()
})

test('the week shows its progress, and the last feedback leads to its Course', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(
    answered(
      planState({
        card: 'active',
        active: { plan_id: 'p1', target_day: '2027-01-31', days_to_goal: 35, today, next: null, week_done: 2, week_total: 4 },
      }),
    ),
  )
  const free = {
    icu_activity_id: 'i92',
    started_at: '2026-12-26T07:00:00',
    workout_id: null,
    workout_name: null,
    feeling_pending: false,
    distance_m: 5000,
  }
  vi.mocked(getRuns).mockResolvedValue(answered({ last_feedback: free, runs: [free] }))
  vi.mocked(getRun).mockResolvedValue(refused('FEELING_REQUIRED'))
  render(<App />)

  expect(await screen.findByRole('img', { name: '2 séances réalisées sur 4 cette semaine' })).toBeDefined()
  fireEvent.click(await screen.findByRole('button', { name: /Course libre/ }))
  expect(await screen.findByRole('heading', { name: 'Course libre' })).toBeDefined()
  expect(getRun).toHaveBeenCalledWith(expect.objectContaining({ path: { icu_activity_id: 'i92' } }))
})

test('a new Objectif is an Épreuve by default, a target date stays possible', async () => {
  serve('done')
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Définir un objectif' }))

  const race = await screen.findByRole('radio', { name: 'C’est une épreuve' })
  expect(race.getAttribute('aria-checked')).toBe('true')
  expect(screen.getByLabelText('Date', { selector: 'input[type="date"]' })).toBeDefined()
  fireEvent.click(screen.getByRole('radio', { name: 'Date cible' }))
  expect(screen.getByText('Ton plan finira au plus tard ce jour-là, sans affûtage.')).toBeDefined()
})

test('the number of Séances is a target: it needs as many available days', async () => {
  serve('done')
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Définir un objectif' }))
  const sessions = await screen.findByLabelText('Jours de course par semaine')
  fireEvent.change(screen.getByLabelText('Date', { selector: 'input[type="date"]' }), { target: { value: '2027-06-06' } })
  fireEvent.change(sessions, { target: { value: '7' } })
  expect(screen.getByText('7 séances chaque semaine ; une de moins pour une semaine allégée ou l’affûtage.')).toBeDefined()
  expect(screen.getByText('Choisis au moins 7 jours disponibles pour 7 séances par semaine.')).toBeDefined()
})

test('after the Épreuve without its run, the Accueil waits for it', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(
    answered(
      planState({
        card: 'active',
        active: {
          plan_id: 'p1',
          target_day: '2027-01-31',
          days_to_goal: -1,
          today: null,
          next: null,
          week_done: 0,
          week_total: 1,
          awaiting_race: true,
        },
      }),
    ),
  )
  render(<App />)
  expect(await screen.findByRole('heading', { name: 'J’attends ta dernière course' })).toBeDefined()
  expect(screen.getByText('Passée')).toBeDefined() // the Épreuve, no longer « Aujourd’hui »
  expect(screen.getByRole('button', { name: 'Rafraîchir' })).toBeDefined()
  expect(screen.getByRole('button', { name: 'Définir un objectif' })).toBeDefined()
})

test('an ended Plan leads to its Bilan, counted without AI', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(
    answered(planState({ card: 'stopped', stopped_plan_id: 'p0', stopped_finished: true })),
  )
  vi.mocked(getReview).mockResolvedValue(
    answered({
      plan_id: 'p0',
      ended: 'finished',
      first_day: '2027-01-05',
      last_day: '2027-04-11',
      goal_distance_m: 42195,
      goal_time_s: 12600,
      race: true,
      chrono_s: 12480,
      planned_m: 600000,
      done_m: 571000,
      sessions_planned: 60,
      sessions_done: 55,
      sessions_missed: 3,
      cancelled: [{ name: 'Footing 8 km', day: '2027-02-02', reason: 'Annulée par toi.' }],
      compliance_pct: 82,
      evaluated: 40,
      not_evaluable: 5,
      ctl_start: 31.2,
      ctl_end: 44.8,
      records: [{ distance_m: 42195, time_s: 12480, day: '2027-04-11' }],
      feelings: { easy: 20, normal: 30, hard: 7 },
      free_runs: [],
      partial: false,
    }),
  )
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Voir ton bilan' }))

  expect(await screen.findByRole('heading', { name: 'Bilan de ton plan' })).toBeDefined()
  expect(screen.getByText(/sur 600 km prévus · 95 % du volume/)).toBeDefined()
  expect(screen.getByText('sur 40 séances évaluées · 5 non évaluables')).toBeDefined()
  expect(screen.getByText('CTL · indicatif')).toBeDefined()
  expect(screen.getByText('1 séance annulée (annulée par toi).')).toBeDefined()
  expect(screen.getByText('nouveau record')).toBeDefined()
  expect(screen.getByRole('button', { name: 'Définir un nouvel objectif' })).toBeDefined()
})

test('a Bilan waiting for a Ressenti asks for it first', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'stopped', stopped_plan_id: 'p0' })))
  vi.mocked(getReview).mockResolvedValue({
    data: undefined,
    error: { code: 'FEELING_REQUIRED', data: { pending: 'i1,i2' } },
  } as never)
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Bilan de ton plan' }))

  expect(await screen.findByText(/Donne d’abord ton Ressenti sur ces Courses/)).toBeDefined()
  expect(screen.getAllByRole('button', { name: /Course à compléter/ })).toHaveLength(2)
})

test('Historique lists the closed Plans, or says there is none yet', async () => {
  serve('done')
  vi.mocked(getPlanHistory).mockResolvedValue(answered([]))
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Historique' }))
  expect(await screen.findByText('Ton premier bilan arrivera à la fin de ce plan.')).toBeDefined()
})

test('a row of Historique opens its Bilan', async () => {
  serve('done')
  vi.mocked(getPlanHistory).mockResolvedValue(
    answered([
      { plan_id: 'p0', ended: 'cancelled', first_day: '2027-01-05', last_day: '2027-02-14', weeks: 6, goal_distance_m: 10000, race: false },
    ]),
  )
  vi.mocked(getReview).mockResolvedValue({ data: undefined, error: { code: 'FEELING_REQUIRED', data: { pending: 'i1' } } } as never)
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Historique' }))
  fireEvent.click(await screen.findByRole('button', { name: /Date cible · 10 km/ }))
  expect(await screen.findByRole('heading', { name: 'Bilan de ton plan' })).toBeDefined()
})

async function openCurrentPlan() {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'p1' })))
  vi.mocked(getPlan).mockResolvedValue(answered(plan()))
  vi.mocked(postAcceptance).mockResolvedValue(answered(plan({ status: 'active' })))
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Valider le plan' }))
  await screen.findByRole('heading', { name: 'Plan actuel' })
}

const job = (changes: object) => answered({ job_id: 7, kind: 'ai_edit', status: 'succeeded', step: null, error_code: null, ...changes })

test('« Modifier › Demander à l’IA »: waiting, then the proposal to confirm', async () => {
  await openCurrentPlan()
  fireEvent.click(screen.getByRole('button', { name: 'Modifier' }))
  fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Demander à l’IA' }))
  const sheet = await screen.findByRole('dialog')
  fireEvent.change(within(sheet).getByLabelText('Ce que tu veux changer'), { target: { value: 'réduis la semaine 1' } })
  vi.mocked(postAiEdit).mockResolvedValue(answered({ job_id: 7 }))
  vi.mocked(getJob).mockResolvedValue(job({ step: 'proposal:pr2' }))
  const asked = disruption({ id: 'pr2', kind: 'ai_edit', subject: 'Ta demande : réduis la semaine 1', why: 'Moins long, pour récupérer.', auto_open: false })
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [asked] }))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Envoyer' }))
  expect(postAiEdit).toHaveBeenCalledWith(expect.objectContaining({ body: { instruction: 'réduis la semaine 1' } }))
  expect(await screen.findByText(/Moins long, pour récupérer\./)).toBeDefined()
  expect(postConfirmation).not.toHaveBeenCalled()
})

test('out of scope or refused: the IA says where to go, and « Réessayer » keeps the phrase', async () => {
  await openCurrentPlan()
  fireEvent.click(screen.getByRole('button', { name: 'Modifier' }))
  fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Demander à l’IA' }))
  const sheet = await screen.findByRole('dialog')
  const field = within(sheet).getByLabelText('Ce que tu veux changer')
  fireEvent.change(field, { target: { value: 'change tout le plan' } })
  vi.mocked(postAiEdit).mockResolvedValue(answered({ job_id: 7 }))
  vi.mocked(getJob).mockResolvedValue(job({ status: 'failed', error_code: 'SCOPE_MULTIPLE_WEEKS' }))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Envoyer' }))
  expect(await within(sheet).findByText(/une demande par semaine/)).toBeDefined()

  vi.mocked(getJob).mockResolvedValue(job({ status: 'failed', error_code: 'LLM_UNAVAILABLE' }))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Envoyer' }))
  expect(await within(sheet).findByText(/Ta demande est gardée/)).toBeDefined()
  expect((within(sheet).getByLabelText('Ce que tu veux changer') as HTMLTextAreaElement).value).toBe('change tout le plan')
  expect(within(sheet).getByRole('button', { name: 'Réessayer' })).toBeDefined()
})

const levels = {
  levels: [
    { value: 'serious' as const, label: 'Forte ou gênante', criteria: 'Elle te fait boiter.' },
    { value: 'light' as const, label: 'Légère', criteria: 'Tu la sens sans qu’elle change ta foulée.' },
    { value: 'other' as const, label: 'Autre', criteria: 'Rien de tout ça.' },
  ],
  consult: 'Consulte un professionnel de santé avant de reprendre.',
}

test('« Blessé »: one question with its criteria, then the proposal before anything changes', async () => {
  await openToCome(toCome())
  vi.mocked(getInjury).mockResolvedValue(answered(levels))
  fireEvent.click(await screen.findByRole('button', { name: 'Empêchement' }))
  fireEvent.click(screen.getByRole('button', { name: 'Blessé' }))
  expect(await screen.findByText('Elle te fait boiter.')).toBeDefined()
  expect(screen.getByText('Tu la sens sans qu’elle change ta foulée.')).toBeDefined()
  vi.mocked(postInjury).mockResolvedValue(
    answered(disruption({ subject: 'Blessé depuis le dimanche 27', why: 'Douleur légère : tes Séances sont réduites de 30 %.', ends_on: '2027-01-02' })),
  )
  fireEvent.click(screen.getByRole('button', { name: 'Légère' }))
  expect(postInjury).toHaveBeenCalledWith(expect.objectContaining({ body: { severity: 'light' } }))
  const sheet = await screen.findByRole('dialog', { name: 'Blessé depuis le dimanche 27' })
  expect(within(sheet).getByText(/réduites de 30 %/)).toBeDefined()
  expect(postConfirmation).not.toHaveBeenCalled()
})

test('« Blessé › Autre »: put the Plan on pause, or stop it', async () => {
  await openToCome(toCome())
  vi.mocked(getInjury).mockResolvedValue(answered(levels))
  fireEvent.click(await screen.findByRole('button', { name: 'Empêchement' }))
  fireEvent.click(screen.getByRole('button', { name: 'Blessé' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Autre' }))
  expect(screen.getByRole('heading', { name: 'Suspendre ou annuler le plan ?' })).toBeDefined()
  expect(screen.getByText('Pour l’annuler : Plan actuel › Arrêter le plan.')).toBeDefined()
  vi.mocked(postInjury).mockResolvedValue(answered(disruption({ why: 'Ton Plan est mis en pause.' })))
  fireEvent.click(screen.getByRole('button', { name: 'Suspendre le plan' }))
  expect(postInjury).toHaveBeenCalledWith(expect.objectContaining({ body: { severity: 'suspend' } }))
  expect(await screen.findByRole('dialog', { name: 'Footing 8 km du mardi 29' })).toBeDefined()
})

test('a Plan in pause: its reason, no Séance du jour, and « Reprendre »', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(
    answered(
      planState({
        card: 'suspended',
        suspended: {
          plan_id: 'p1',
          reason: 'Blessure : douleur forte ou gênante.',
          since: '2026-12-27',
          consult: 'Consulte un professionnel de santé avant de reprendre.',
          target_day: '2027-01-31',
        },
      }),
    ),
  )
  render(<App />)
  expect(await screen.findByRole('heading', { name: 'Plan en pause' })).toBeDefined()
  expect(screen.getByText('Blessure : douleur forte ou gênante.')).toBeDefined()
  expect(screen.getByText(/Depuis le dimanche 27 décembre/)).toBeDefined()
  expect(screen.queryByRole('button', { name: 'Voir le détail' })).toBeNull()
  expect(screen.getByRole('button', { name: 'Reprendre' })).toBeDefined()
})

test('past its date in pause: the Accueil says the Plan was cancelled', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'stopped', stopped_plan_id: 'p1', stopped_expired: true })))
  render(<App />)
  expect(await screen.findByRole('heading', { name: 'Plan arrêté' })).toBeDefined()
  expect(screen.getByText(/passée pendant la pause/)).toBeDefined()
})

test('« Revoir le plan »: a revision is generated while the Plan goes on', async () => {
  await openCurrentPlan()
  vi.mocked(postRevision).mockResolvedValue(answered({ plan_id: 'r1', job_id: 4, status: 'generating' }))
  vi.mocked(getPlan).mockResolvedValue(answered(plan({ id: 'r1', status: 'generating', revises_id: 'p1', not_kept: [] })))
  fireEvent.click(screen.getByRole('button', { name: 'Revoir le plan' }))
  expect(await screen.findByRole('heading', { name: 'Révision du plan' })).toBeDefined()
  expect(postRevision).toHaveBeenCalled()
})

test('a revision to read names the Séances it does not keep, and the Plan can be kept', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'r1' })))
  vi.mocked(getPlan).mockResolvedValue(
    answered(plan({ id: 'r1', revises_id: 'p1', not_kept: ['Footing 8 km du mardi 29'] })),
  )
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))
  expect(await screen.findByRole('heading', { name: 'Révision du plan' })).toBeDefined()
  expect(screen.getByText(/non conservées : Footing 8 km du mardi 29/)).toBeDefined()
  vi.mocked(postAbandon).mockResolvedValue(answered({}))
  fireEvent.click(screen.getByRole('button', { name: 'Garder mon plan actuel' }))
  expect(postAbandon).toHaveBeenCalledWith(expect.objectContaining({ path: { plan_id: 'r1' } }))
})

test('a revision whose Plan stopped meanwhile says so instead of waiting', async () => {
  await openCurrentPlan()
  vi.mocked(postRevision).mockResolvedValue(answered({ plan_id: 'r1', job_id: 4, status: 'generating' }))
  vi.mocked(getPlan).mockResolvedValue(answered(plan({ id: 'r1', status: 'abandoned', revises_id: 'p1', not_kept: [] })))
  fireEvent.click(screen.getByRole('button', { name: 'Revoir le plan' }))
  expect(await screen.findByText(/cette révision est abandonnée/)).toBeDefined()
})

test('a failed revision says why, and « Revenir au plan » changes nothing', async () => {
  await openCurrentPlan()
  vi.mocked(postRevision).mockResolvedValue(answered({ plan_id: 'r1', job_id: 4, status: 'generating' }))
  vi.mocked(getPlan).mockResolvedValue(
    answered(plan({ id: 'r1', status: 'failed', revises_id: 'p1', not_kept: [], error_code: 'LLM_UNAVAILABLE', error_message: 'L’IA ne répond pas.' })),
  )
  fireEvent.click(screen.getByRole('button', { name: 'Revoir le plan' }))
  expect(await screen.findByRole('heading', { name: 'Révision non créée' })).toBeDefined()
  expect(screen.getByText('Ton Plan actuel n’a pas changé.')).toBeDefined()
  vi.mocked(postBackToPlan).mockResolvedValue(answered(undefined))
  fireEvent.click(screen.getByRole('button', { name: 'Revenir au plan' }))
  expect(postBackToPlan).toHaveBeenCalledWith(expect.objectContaining({ path: { plan_id: 'r1' } }))
})

test('a Plan in pause offers « Reprendre », and its review can be put off', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'r1' })))
  vi.mocked(getPlan).mockResolvedValue(answered(plan({ id: 'r1', revises_id: 'p1', resuming: true, not_kept: [] })))
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))
  expect(await screen.findByRole('heading', { name: 'Reprise du plan' })).toBeDefined()
  vi.mocked(postAbandon).mockResolvedValue(answered({}))
  fireEvent.click(screen.getByRole('button', { name: 'Ne pas reprendre maintenant' }))
  expect(postAbandon).toHaveBeenCalled()
})

test('the Plan in pause: « Reprendre » starts its new version', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'p1' })))
  vi.mocked(getPlan).mockResolvedValue(answered(plan({ status: 'suspended' })))
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))
  expect(await screen.findByRole('heading', { name: 'Plan en pause' })).toBeDefined()
  vi.mocked(postRevision).mockResolvedValue(answered({ plan_id: 'r1', job_id: 4, status: 'generating' }))
  vi.mocked(getPlan).mockResolvedValue(answered(plan({ id: 'r1', status: 'generating', revises_id: 'p1', resuming: true, not_kept: [] })))
  fireEvent.click(screen.getByRole('button', { name: 'Reprendre' }))
  expect(await screen.findByRole('heading', { name: 'Révision du plan' })).toBeDefined()
})

test('a Plan in Mode Reprise marks its weeks « reprise »', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'p1' })))
  const base = plan()
  vi.mocked(getPlan).mockResolvedValue(answered({ ...base, weeks: base.weeks.map((w, i) => ({ ...w, recovery: i === 0 })) }))
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))
  expect(await screen.findByText('reprise')).toBeDefined()
})

test('too late after a break: the length and the date, with « Nouvel objectif » and « Arrêter le plan »', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'p1' })))
  vi.mocked(getPlan).mockResolvedValue(answered(plan({ status: 'suspended' })))
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))
  const said = '20 jours sans courir, et ton Objectif est le 23/01/2027 : moins de 4 semaines pour reprendre.'
  vi.mocked(postRevision).mockResolvedValue(refused('RECOVERY_TOO_LATE', said))
  fireEvent.click(await screen.findByRole('button', { name: 'Reprendre' }))
  const alert = await screen.findByRole('alert')
  expect(within(alert).getByText(said)).toBeDefined()
  expect(within(alert).getByRole('button', { name: 'Nouvel objectif' })).toBeDefined()
  expect(within(alert).getByRole('button', { name: 'Arrêter le plan' })).toBeDefined()
})

test('new paces: the sheet shows the threshold before and after, then « Confirmer »', async () => {
  serve('done')
  const paces = disruption({
    id: 'pr9',
    kind: 'pace_threshold',
    subject: 'Nouvelles allures',
    why: 'Fin du Mode Reprise : vitesse critique sur 2 distances.',
    changes: [],
    expires_on: null,
    threshold_from_s_per_km: 265,
    threshold_to_s_per_km: 249,
  })
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [paces] }))
  render(<App />)
  const sheet = await screen.findByRole('dialog')
  expect(within(sheet).getByText(/Seuil d’allure/)).toBeDefined()
  expect(within(sheet).getByText('4:25 /km')).toBeDefined()
  expect(within(sheet).getByText('4:09 /km')).toBeDefined()
  expect(within(sheet).getByRole('button', { name: 'Confirmer' })).toBeDefined()
})

const advice = () =>
  disruption({ id: 'pr7', kind: 'plan_revision', subject: 'Revoir ton Plan ?', why: '15 jours sans Course : ton Plan ne colle plus à ce que tu fais.', changes: [], expires_on: null })

test('the advice opens by itself with its figure; « Revoir le plan » starts a revision', async () => {
  serve('done')
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [advice()] }))
  render(<App />)
  const sheet = await screen.findByRole('dialog')
  expect(within(sheet).getByText(/15 jours sans Course/)).toBeDefined()
  expect(within(sheet).queryByRole('button', { name: 'Décider plus tard' })).toBeNull()
  vi.mocked(postAdvisedRevision).mockResolvedValue(answered({ plan_id: 'r1', status: 'generating' }))
  vi.mocked(getPlan).mockResolvedValue(answered(plan({ id: 'r1', status: 'generating', revises_id: 'p1', not_kept: [] })))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Revoir le plan' }))
  expect(postAdvisedRevision).toHaveBeenCalledWith(expect.objectContaining({ path: { proposal_id: 'pr7' } }))
  expect(await screen.findByRole('heading', { name: 'Révision du plan' })).toBeDefined()
})

test('refused, the advice stays open with why; « Fermer » closes it for the episode', async () => {
  serve('done')
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [advice()] }))
  render(<App />)
  const sheet = await screen.findByRole('dialog')
  vi.mocked(postAdvisedRevision).mockResolvedValue(refused('RECOVERY_TOO_LATE', '20 jours sans courir, et ton Objectif est le 23/01/2027.'))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Revoir le plan' }))
  expect(await within(sheet).findByText(/20 jours sans courir/)).toBeDefined()
  vi.mocked(postProposalRefusal).mockResolvedValue(answered({}))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Fermer' }))
  expect(postProposalRefusal).toHaveBeenCalledWith(expect.objectContaining({ path: { proposal_id: 'pr7' } }))
})

test('a lightening for fatigue cites the measured gap, keeps its three answers and no midnight', async () => {
  serve('done')
  const lightening = disruption({
    id: 'pr8',
    kind: 'overload',
    subject: 'Fatigue observée',
    why: "Tes 3 dernières Courses étaient 🥵, et ta FC au repos est à 56 bpm sur 7 jours, contre 52 d'habitude. Je te propose d'alléger de 20 % : tes Séances deviennent de l'endurance jusqu'au samedi 2.",
    changes: [
      { workout_id: 'w1', name: 'Seuil 8 km', day: '2026-12-29', distance_m: 8000, after_name: 'Footing 6,4 km', after_day: '2026-12-29', after_distance_m: 6400 },
    ],
    expires_on: null,
    ends_on: '2027-01-02',
  })
  vi.mocked(getPendingActions).mockResolvedValue(answered({ feelings: [], attachments: [], proposals: [lightening] }))
  render(<App />)
  const sheet = await screen.findByRole('dialog')
  expect(within(sheet).getByText(/56 bpm sur 7 jours, contre 52/)).toBeDefined()
  expect(within(sheet).getByText(/Jusqu’au/)).toBeDefined()
  expect(within(sheet).queryByText(/minuit/)).toBeNull()
  for (const name of ['Confirmer', 'Refuser', 'Décider plus tard'])
    expect(within(sheet).getByRole('button', { name })).toBeDefined()
})

test('a Séance to come shows its whole distance and duration', async () => {
  await openToCome(toCome())
  const about = await screen.findByRole('region', { name: 'But de la séance' })
  expect(within(about).getByText('distance').nextSibling?.textContent).toBe('8 km')
  expect(within(about).getByText('durée')).toBeDefined()
})

test('« Arrêter le plan » gets the last runs before it cancels', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'proposed', proposed_plan_id: 'p1' })))
  vi.mocked(getPlan).mockResolvedValue(answered(plan({ status: 'active' })))
  await openTab('Plan')
  fireEvent.click(await screen.findByRole('button', { name: 'Relire' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Arrêter le plan' }))
  await vi.waitFor(() => expect(getJob).toHaveBeenCalled())
  let received = () => {}
  vi.mocked(postSync).mockClear()
  vi.mocked(getJob).mockReturnValue(
    new Promise((resolve) => {
      received = () =>
        resolve(answered({ job_id: 7, kind: 'sync', status: 'succeeded', steps_done: 2, steps_total: 2, step: null, error_code: null }))
    }) as never,
  )
  vi.mocked(postStop).mockResolvedValue(answered(plan({ status: 'cancelled' })))
  fireEvent.click(screen.getByRole('button', { name: 'Arrêter le plan' }))
  await vi.waitFor(() => expect(postSync).toHaveBeenCalled())
  expect(postStop).not.toHaveBeenCalled()
  received()
  await vi.waitFor(() => expect(postStop).toHaveBeenCalled())
})

test('the Bilan of a target date without an effort says « pas de chrono »', async () => {
  serve('done')
  vi.mocked(getPlanState).mockResolvedValue(answered(planState({ card: 'stopped', stopped_plan_id: 'p0', stopped_finished: true })))
  vi.mocked(getReview).mockResolvedValue(
    answered({
      plan_id: 'p0', ended: 'finished', first_day: '2027-01-05', last_day: '2027-02-14', goal_distance_m: 10000, goal_time_s: 2700,
      race: false, chrono_s: null, planned_m: 0, done_m: 0, sessions_planned: 0, sessions_done: 0, sessions_missed: 0, cancelled: [],
      compliance_pct: null, evaluated: 0, not_evaluable: 0, ctl_start: null, ctl_end: null, records: [], feelings: {}, free_runs: [], partial: false,
    }),
  )
  render(<App />)
  fireEvent.click(await screen.findByRole('button', { name: 'Voir ton bilan' }))
  expect(await screen.findByText(/pas de chrono/)).toBeDefined()
})
