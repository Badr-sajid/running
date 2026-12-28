import {
  getAiCost,
  getEditOptions,
  getGoalForm,
  getMoveOptions,
  getPlan,
  getPlanState,
  getPlanHistory,
  getPublication,
  getReview,
  getWorkout,
  postAbandon,
  postBackToPlan,
  postRevision,
  postAcceptance,
  postCancellation,
  postChronoCheck,
  postGeneration,
  postEdit,
  postEditPreview,
  postGoal,
  postMove,
  postRefusal,
  postRegeneration,
  postResync,
  postStop,
  type AiCostOut,
  type ChronoOut,
  type DayOptionOut,
  type EditIn,
  type EditOptionsOut,
  type EditPreviewOut,
  type GoalCreated,
  type GoalForm,
  type GoalIn,
  type Generation,
  type MoveOptionsOut,
  type PlanOut,
  type PlanStateOut,
  type PublicationOut,
  type ReviewOut,
  type StepOut,
  type WeekOut,
  type WorkoutOut,
  type WorkoutSummary,
} from '../api'
import { ApiError, send } from './http'

export type {
  AiCostOut,
  ChronoOut,
  DayOptionOut,
  EditIn,
  EditOptionsOut,
  EditPreviewOut,
  MoveOptionsOut,
  GoalCreated,
  GoalForm,
  GoalIn,
  Generation,
  PlanOut,
  PlanStateOut,
  PublicationOut,
  StepOut,
  WeekOut,
  WorkoutOut,
  WorkoutSummary,
}

const plan = (planId: string) => ({ path: { plan_id: planId } })

export const readPlanState = () => send((signal) => getPlanState({ signal }))
export const readGoalForm = () => send((signal) => getGoalForm({ signal }))
export const createGoal = (body: GoalIn) => send((signal) => postGoal({ body, signal }))
export const checkChrono = (body: { distance_m: number; time_s: number; target_day: string }) =>
  send((signal) => postChronoCheck({ body, signal }))
export const generate = (goalId: string) => send((signal) => postGeneration({ path: { goal_id: goalId }, signal }))
export const readPlan = (planId: string) => send((signal) => getPlan({ ...plan(planId), signal }))
export const refusePlan = (planId: string, instruction: string) =>
  send((signal) => postRefusal({ ...plan(planId), body: { instruction }, signal }))
export const regeneratePlan = (planId: string) => send((signal) => postRegeneration({ ...plan(planId), signal }))
export const abandonPlan = (planId: string) => send((signal) => postAbandon({ ...plan(planId), signal }))
export const acceptPlan = (planId: string, replaceActive: boolean) =>
  send((signal) => postAcceptance({ ...plan(planId), body: { replace_active: replaceActive }, signal }))
// « Revoir le plan » (stories 7.3, 7.4): generated, read, then applied to the same Plan.
export const requestRevision = () => send((signal) => postRevision({ signal }))
export const backToPlan = (planId: string) => send((signal) => postBackToPlan({ ...plan(planId), signal }))
export const stopPlan = (planId: string) => send((signal) => postStop({ ...plan(planId), signal }))
export const readWorkout = (workoutId: string) =>
  send((signal) => getWorkout({ path: { workout_id: workoutId }, signal }))
export const cancelWorkout = (workoutId: string) =>
  send((signal) => postCancellation({ path: { workout_id: workoutId }, signal }))
// « Déplacer » (story 6.1): the server judges each day; « Enregistrer » sends one.
export const readMoveOptions = (workoutId: string, week?: string) =>
  send((signal) => getMoveOptions({ path: { workout_id: workoutId }, query: week ? { week } : undefined, signal }))
export const moveWorkout = (workoutId: string, day: string) =>
  send((signal) => postMove({ path: { workout_id: workoutId }, body: { day }, signal }))
// « Modifier à la main » (story 6.2): judged live, saved on « Enregistrer ».
export const readEditOptions = (workoutId: string) =>
  send((signal) => getEditOptions({ path: { workout_id: workoutId }, signal }))
export const previewEdit = (workoutId: string, body: EditIn) =>
  send((signal) => postEditPreview({ path: { workout_id: workoutId }, body, signal }))
export const editWorkout = (workoutId: string, body: EditIn) =>
  send((signal) => postEdit({ path: { workout_id: workoutId }, body, signal }))
export const readAiCost = () => send((signal) => getAiCost({ signal }))
export const readPublication = () => send((signal) => getPublication({ signal }))
export const resync = () => send((signal) => postResync({ signal }))

// The Bilan (story 5.4): frozen once; until every Ressenti is given, the runs to ask.
export type ReviewScreen = { review: ReviewOut; pending: [] } | { review: null; pending: string[] }
export const readReview = async (planId: string): Promise<ReviewScreen> => {
  try {
    return { review: await send((signal) => getReview({ path: { plan_id: planId }, signal })), pending: [] }
  } catch (error) {
    if (error instanceof ApiError && error.code === 'FEELING_REQUIRED')
      return { review: null, pending: (error.data.pending ?? '').split(',').filter(Boolean) }
    throw error
  }
}

// Plan › Historique (story 5.5)
export const readPlanHistory = () => send((signal) => getPlanHistory({ signal }))
