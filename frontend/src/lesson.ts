import type { Level, Question, Today, WeeklyTest } from './api'

export type Screen =
  | 'home'
  | 'learn'
  | 'practice'
  | 'done'
  | 'blitz'
  | 'test'
  | 'test-done'
  | 'collection'
  | 'parent'

export const LEVELS: Record<Level, { label: string; icon: string }> = {
  remember: { label: 'Remember', icon: '🧠' },
  understand: { label: 'Understand', icon: '💡' },
  apply: { label: 'Apply', icon: '🔧' },
  analyze: { label: 'Analyze', icon: '🔍' },
  evaluate: { label: 'Evaluate', icon: '⚖️' },
  create: { label: 'Create', icon: '🎨' },
}

export function isAnswered(question: Question): boolean {
  return question.chosen !== null || question.response !== null
}

/** Where to resume when the lesson is (re)opened. */
export function resumeScreen(today: Today): Screen {
  if (today.completed) return 'done'
  return today.questions.some(isAnswered) ? 'practice' : 'learn'
}

export function firstUnanswered(questions: Question[]): number {
  const index = questions.findIndex((q) => !isAnswered(q))
  return index === -1 ? questions.length : index
}

export function countCorrect(questions: Question[]): number {
  return questions.filter((q) => q.correct).length
}

export function withAnswer<T extends { questions: Question[]; completed: boolean }>(
  set: T,
  answered: Question,
): T {
  const questions = set.questions.map((q) => (q.id === answered.id ? answered : q))
  return { ...set, questions, completed: questions.every(isAnswered) }
}

export function levelChange(test: WeeklyTest): 'up' | 'down' | null {
  if (!test.completed || test.current_grade === test.grade) return null
  return test.current_grade > test.grade ? 'up' : 'down'
}
