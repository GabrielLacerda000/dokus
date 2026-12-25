import type { ExecutionStatus, Step, StepKey, StepState } from '../../shared/types/documents'

// The API reports only the Execution status, so each status maps to what it implies and no more.
const PIPELINES: Record<ExecutionStatus, [StepKey, StepState][]> = {
  pending: [['queue', 'active'], ['processing', 'pending'], ['review', 'pending'], ['finalize', 'pending']],
  running: [['queue', 'done'], ['processing', 'active'], ['review', 'pending'], ['finalize', 'pending']],
  awaiting_review: [['queue', 'done'], ['processing', 'done'], ['review', 'waiting'], ['finalize', 'pending']],
  // A completed Execution may or may not have been reviewed: the step is left out.
  completed: [['queue', 'done'], ['processing', 'done'], ['finalize', 'done']],
  rejected: [['queue', 'done'], ['processing', 'done'], ['review', 'done'], ['finalize', 'skipped']],
  failed: [['queue', 'done'], ['processing', 'failed'], ['finalize', 'skipped']],
}

export const stepsFor = (status: ExecutionStatus): Step[] => PIPELINES[status].map(([key, state]) => ({ key, state }))
