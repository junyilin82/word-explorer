import type { Debate, DebateStage } from './api'

export const DEBATE_STEPS: { stage: DebateStage; label: string }[] = [
  { stage: 'warmup', label: 'Warm-up' },
  { stage: 'side', label: 'Pick a side' },
  { stage: 'opening', label: 'Opening' },
  { stage: 'rebuttal', label: 'Rebuttal' },
  { stage: 'closing', label: 'Closing' },
  { stage: 'judge', label: 'Judge' },
]

export function stepState(current: DebateStage, step: DebateStage): 'done' | 'current' | '' {
  const order = [...DEBATE_STEPS.map((s) => s.stage), 'done']
  const diff = order.indexOf(current) - order.indexOf(step)
  if (diff > 0) return 'done'
  return diff === 0 ? 'current' : ''
}

export function stepLabel(stage: DebateStage): string {
  return DEBATE_STEPS.find((s) => s.stage === stage)?.label ?? stage
}

/** Challenge day: arguing the side the kid doesn't believe. */
export function isFlipped(debate: Debate): boolean {
  return debate.side !== null && debate.side !== debate.believed_side
}
