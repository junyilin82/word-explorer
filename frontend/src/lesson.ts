import type { Lesson, Level, Question, WeeklyTest } from './api'

export type Screen =
  | 'home'
  | 'learn'
  | 'practice'
  | 'done'
  | 'blitz'
  | 'test'
  | 'test-done'
  | 'collection'
  | 'debate'
  | 'parent'

export const LEVELS: Record<Level, { label: string; icon: string }> = {
  remember: { label: 'Remember', icon: '🧠' },
  spell: { label: 'Spell', icon: '✏️' },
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
export function resumeScreen(lesson: Lesson): Screen {
  if (lesson.completed) return 'done'
  return lesson.questions.some(isAnswered) ? 'practice' : 'learn'
}

/** Where to resume: the first question with something left to do. */
export function firstUnfinished(questions: Question[]): number {
  const index = questions.findIndex((q) => !q.finished)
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

/**
 * Marks each letter of the correct word as matched or missed in the attempt, using
 * the longest common subsequence so one extra or missing letter doesn't make every
 * later letter look wrong.
 */
export function spellingDiff(attempt: string, word: string): { char: string; ok: boolean }[] {
  const a = attempt.trim().toLowerCase()
  const w = word.toLowerCase()
  const lcs = Array.from({ length: w.length + 1 }, () => new Array<number>(a.length + 1).fill(0))
  for (let i = w.length - 1; i >= 0; i--) {
    for (let j = a.length - 1; j >= 0; j--) {
      lcs[i][j] = w[i] === a[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1])
    }
  }
  const result: { char: string; ok: boolean }[] = []
  let i = 0
  let j = 0
  while (i < w.length) {
    if (j < a.length && w[i] === a[j]) {
      result.push({ char: word[i++], ok: true })
      j++
    } else if (j < a.length && lcs[i][j + 1] >= lcs[i + 1][j]) {
      j++ // skip an extra letter in the attempt
    } else {
      result.push({ char: word[i++], ok: false })
    }
  }
  return result
}

/** Written answers can be revised, but that's optional once he has seen an example. */
export function canMoveOn(question: Question, exampleShown: boolean): boolean {
  if (!isAnswered(question)) return false
  if (question.kind === 'written') return !question.can_retry || exampleShown
  return question.finished
}

/** The feedback line for multiple-choice and spelling questions. */
export function feedbackFor(question: Question): { text: string; good: boolean } {
  const good = question.correct === true || question.retry_correct === true
  if (question.kind === 'spelling') {
    if (question.correct) return { text: 'Perfect spelling! ⭐', good }
    if (question.retry_correct) return { text: 'Got it! Now you know how to spell it. ✅', good }
    return { text: 'Almost! The red letters are the tricky ones. Now type it the right way:', good }
  }
  if (question.correct) return { text: 'Great job! ⭐', good }
  if (question.can_retry) return { text: 'Not quite. Try again! 🤔', good }
  if (question.retry_correct) return { text: 'You got it on the second try! 👍', good }
  return { text: "The green one is the answer. You'll get it next time! 💪", good }
}

/** "2026-12-01" → "Tuesday", read as a local date so the time zone can't shift it. */
export function weekdayName(day: string): string {
  const [year, month, date] = day.split('-').map(Number)
  return new Date(year, month - 1, date).toLocaleDateString('en-US', { weekday: 'long' })
}
