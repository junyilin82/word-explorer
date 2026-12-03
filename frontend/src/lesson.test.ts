import { describe, expect, it } from 'vitest'
import type { Lesson, Question, WeeklyTest } from './api'
import {
  canMoveOn,
  countCorrect,
  feedbackFor,
  firstUnfinished,
  isAnswered,
  levelChange,
  resumeScreen,
  spellingDiff,
  weekdayName,
  withAnswer,
} from './lesson'

function question(id: number, chosen: number | null = null, correct: boolean | null = null): Question {
  return {
    id,
    kind: 'choice',
    word: 'eager',
    level: 'remember',
    prompt: 'What does "eager" mean?',
    options: ['a', 'b'],
    chosen,
    response: null,
    feedback: null,
    score: null,
    correct,
    retry_chosen: null,
    retry_response: null,
    retry_feedback: null,
    retry_score: null,
    retry_correct: null,
    example_answer: null,
    can_retry: chosen !== null && correct === false,
    finished: chosen !== null && correct === true,
    answer: chosen === null ? null : 0,
  }
}

function lesson(questions: Question[], completed = false): Lesson {
  return { day: '2026-12-02', words: [], questions, completed }
}

describe('resumeScreen', () => {
  it('starts with the word cards on a fresh day', () => {
    expect(resumeScreen(lesson([question(1)]))).toBe('learn')
  })

  it('resumes practice once any question is answered', () => {
    expect(resumeScreen(lesson([question(1, 0, true), question(2)]))).toBe('practice')
  })

  it('shows the finish screen for a completed day', () => {
    expect(resumeScreen(lesson([question(1, 0, true)], true))).toBe('done')
  })
})

describe('firstUnfinished', () => {
  it('finds the first open question', () => {
    expect(firstUnfinished([question(1, 0, true), question(2), question(3)])).toBe(1)
  })

  it('resumes at a miss that still has its retry', () => {
    expect(firstUnfinished([question(1, 0, true), question(2, 1, false), question(3)])).toBe(1)
  })

  it('returns the length when everything is finished', () => {
    expect(firstUnfinished([question(1, 0, true)])).toBe(1)
  })
})

describe('countCorrect', () => {
  it('counts only correct answers', () => {
    expect(countCorrect([question(1, 0, true), question(2, 1, false), question(3)])).toBe(1)
  })
})

describe('withAnswer', () => {
  it('replaces the answered question and keeps the rest', () => {
    const before = lesson([question(1), question(2)])
    const after = withAnswer(before, question(1, 0, true))
    expect(after.questions[0].correct).toBe(true)
    expect(after.questions[1]).toBe(before.questions[1])
    expect(after.completed).toBe(false)
  })

  it('marks the day complete after the last answer', () => {
    const after = withAnswer(lesson([question(1, 0, true), question(2)]), question(2, 1, false))
    expect(after.completed).toBe(true)
  })
})

describe('isAnswered', () => {
  it('counts a written response as answered', () => {
    expect(isAnswered({ ...question(1), kind: 'written', response: 'Yes, because…' })).toBe(true)
  })

  it('is false before any answer', () => {
    expect(isAnswered(question(1))).toBe(false)
  })
})

describe('levelChange', () => {
  const test = (completed: boolean, grade: number, current_grade: number): WeeklyTest => ({
    id: 1,
    questions: [],
    completed,
    score_percent: completed ? 90 : null,
    grade,
    current_grade,
  })

  it('reports a move up or down after the test', () => {
    expect(levelChange(test(true, 4, 5))).toBe('up')
    expect(levelChange(test(true, 5, 4))).toBe('down')
  })

  it('is null when the level stayed or the test is unfinished', () => {
    expect(levelChange(test(true, 4, 4))).toBeNull()
    expect(levelChange(test(false, 4, 5))).toBeNull()
  })
})

describe('spellingDiff', () => {
  const missed = (attempt: string, word: string) =>
    spellingDiff(attempt, word)
      .filter((l) => !l.ok)
      .map((l) => l.char)
      .join('')

  it('marks nothing for a correct spelling, ignoring case and spaces', () => {
    expect(missed(' Fragile ', 'fragile')).toBe('')
  })

  it('marks a wrong letter', () => {
    expect(missed('reluctent', 'reluctant')).toBe('a')
  })

  it('marks a missing letter without blaming the rest of the word', () => {
    expect(missed('acomplish', 'accomplish')).toBe('c')
  })

  it('handles an extra letter', () => {
    expect(missed('fragille', 'fragile')).toBe('')
  })

  it('marks everything for an empty attempt', () => {
    expect(missed('', 'calm')).toBe('calm')
  })
})

describe('canMoveOn', () => {
  it('waits for the retry after a missed choice', () => {
    expect(canMoveOn(question(1, 0, false), false)).toBe(false)
    expect(canMoveOn({ ...question(1, 0, false), can_retry: false, finished: true }, false)).toBe(true)
  })

  it('lets a written answer move on after the example, without revising', () => {
    const written = { ...question(1), kind: 'written' as const, response: 'No.', score: 1, can_retry: true }
    expect(canMoveOn(written, false)).toBe(false)
    expect(canMoveOn(written, true)).toBe(true)
  })

  it('never moves on before the first try', () => {
    expect(canMoveOn(question(1), true)).toBe(false)
  })
})

describe('feedbackFor', () => {
  it('asks for another pick after a first miss', () => {
    expect(feedbackFor(question(1, 0, false)).text).toContain('Try again')
  })

  it('praises a right second try without counting it as first-try correct', () => {
    const retried = { ...question(1, 0, false), can_retry: false, retry_correct: true, finished: true }
    expect(feedbackFor(retried)).toEqual({ text: 'You got it on the second try! 👍', good: true })
  })

  it('asks to retype a misspelled word', () => {
    const spelling = { ...question(1), kind: 'spelling' as const, response: 'oberve', correct: false }
    expect(feedbackFor(spelling).text).toContain('type it the right way')
  })
})

describe('weekdayName', () => {
  it('names the day of an ISO date', () => {
    expect(weekdayName('2026-12-01')).toBe('Tuesday')
    expect(weekdayName('2026-12-04')).toBe('Friday')
  })
})
