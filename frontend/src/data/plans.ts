import {
  getAiCost,
  getGoalForm,
  getPlan,
  getPlanState,
  getPublication,
  getWorkout,
  postAbandon,
  postAcceptance,
  postCancellation,
  postChronoCheck,
  postGeneration,
  postGoal,
  postRefusal,
  postRegeneration,
  postResync,
  postStop,
  type AiCostOut,
  type ChronoOut,
  type GoalCreated,
  type GoalForm,
  type GoalIn,
  type Generation,
  type PlanOut,
  type PlanStateOut,
  type PublicationOut,
  type StepOut,
  type WeekOut,
  type WorkoutOut,
  type WorkoutSummary,
} from '../api'
import { send } from './http'

export type {
  AiCostOut,
  ChronoOut,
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
export const stopPlan = (planId: string) => send((signal) => postStop({ ...plan(planId), signal }))
export const readWorkout = (workoutId: string) =>
  send((signal) => getWorkout({ path: { workout_id: workoutId }, signal }))
export const cancelWorkout = (workoutId: string) =>
  send((signal) => postCancellation({ path: { workout_id: workoutId }, signal }))
export const readAiCost = () => send((signal) => getAiCost({ signal }))
export const readPublication = () => send((signal) => getPublication({ signal }))
export const resync = () => send((signal) => postResync({ signal }))
