export type Level = 'remember' | 'spell' | 'understand' | 'apply' | 'analyze' | 'evaluate' | 'create'

export interface WordCard {
  word: string
  part_of_speech: string
  meaning: string
  example: string
}

export interface Question {
  id: number
  kind: 'choice' | 'spelling' | 'written'
  word: string
  level: Level
  prompt: string
  options: string[]
  chosen: number | null
  response: string | null
  feedback: string | null
  score: number | null
  correct: boolean | null
  /** One more try after a miss; only the first try counts toward scores. */
  retry_chosen: number | null
  retry_response: string | null
  retry_feedback: string | null
  retry_score: number | null
  retry_correct: boolean | null
  example_answer: string | null
  can_retry: boolean
  /** Nothing left to do, so the right answer is shown. */
  finished: boolean
  answer: number | null
}

export interface Lesson {
  day: string
  words: WordCard[]
  questions: Question[]
  completed: boolean
}

export interface Progress {
  xp: number
  streak: number
  words_learned: number
  grade: number
}

export interface WeeklyTest {
  id: number
  questions: Question[]
  completed: boolean
  score_percent: number | null
  /** Grade the test was taken at; compare with current_grade to see a level change. */
  grade: number
  current_grade: number
}

export interface Week {
  week: string
  weekend_challenge: boolean
  words: WordCard[]
  test: WeeklyTest | null
  blitz_best: number | null
  /** Earlier weekdays this week whose lesson was skipped or left unfinished. */
  catch_up_days: string[]
}

export interface CollectionWord extends WordCard {
  grade: number
}

export interface Badge {
  id: string
  icon: string
  title: string
  description: string
  earned: boolean
}

export interface Collection {
  words: CollectionWord[]
  badges: Badge[]
}

export interface ParentSummary {
  grade: number
  spelling: { attempts: number; correct: number }
  available_grades: number[]
  progress: Progress
  tests: { week: string; grade: number; score_percent: number }[]
  struggling_words: { word: string; attempts: number; correct: number }[]
  written_answers: {
    day: string
    kind: string
    level: Level
    prompt: string
    response: string
    feedback: string
    score: number
  }[]
  debates: { day: string; motion: string; believed_side: Side | null; side: Side | null; turns: DebateTurn[] }[]
}

export type Side = 'for' | 'against'

export type DebateStage = 'warmup' | 'side' | 'opening' | 'rebuttal' | 'closing' | 'judge' | 'done'

export interface DebateTurn {
  stage: DebateStage
  level: Level
  argument: string
  score: number
  did_well: string
  improve: string
  tip: string
  opponent_reply: string | null
  vocab_words: string[]
}

export interface Debate {
  id: number
  day: string
  motion: string
  skill: {
    name: string
    explanation: string
    example: string
    check_prompt: string
    check_options: string[]
    /** Revealed only after the warm-up is answered. */
    check_answer: number | null
  }
  warmup_choice: number | null
  warmup_correct: boolean | null
  believed_side: Side | null
  side: Side | null
  stage: DebateStage
  /** What to write now, during a writing turn. */
  prompt: string | null
  level: Level | null
  turns: DebateTurn[]
  completed: boolean
  streak: number
  /** This week's words, which earn bonus XP in an argument. */
  week_words: string[]
}

export interface BlitzCard {
  meaning: string
  options: string[]
  answer: number
}

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    throw new ApiError(`${init?.method ?? 'GET'} ${path} failed: ${response.status}`, response.status)
  }
  return response.json() as Promise<T>
}

export const fetchToday = () => request<Lesson>('/api/today')

export const fetchLesson = (day: string) => request<Lesson>(`/api/lessons/${day}`)

export const fetchProgress = () => request<Progress>('/api/progress')

export const submitAnswer = (questionId: number, choice: number) =>
  request<Question>(`/api/questions/${questionId}/answer`, {
    method: 'POST',
    body: JSON.stringify({ choice }),
  })

export const submitSpelling = (questionId: number, spelling: string) =>
  request<Question>(`/api/questions/${questionId}/spell`, {
    method: 'POST',
    body: JSON.stringify({ spelling }),
  })

export const submitResponse = (questionId: number, response: string) =>
  request<Question>(`/api/questions/${questionId}/respond`, {
    method: 'POST',
    body: JSON.stringify({ response }),
  })

export const fetchWeek = () => request<Week>('/api/week')

export const startWeeklyTest = () => request<WeeklyTest>('/api/week/test', { method: 'POST' })

export const fetchBlitzDeck = () =>
  request<{ cards: BlitzCard[] }>('/api/week/blitz').then((deck) => deck.cards)

export const submitBlitzScore = (score: number) =>
  request<{ best: number }>('/api/week/blitz', {
    method: 'POST',
    body: JSON.stringify({ score }),
  }).then((result) => result.best)

export const fetchCollection = () => request<Collection>('/api/collection')

const parentHeaders = (pin: string) => ({ 'X-Parent-Pin': pin })

export const fetchParentSummary = (pin: string) =>
  request<ParentSummary>('/api/parent/summary', { headers: parentHeaders(pin) })

export const setParentGrade = (pin: string, grade: number) =>
  request<Progress>('/api/parent/grade', {
    method: 'PUT',
    headers: parentHeaders(pin),
    body: JSON.stringify({ grade }),
  })

export const fetchDebate = () => request<Debate>('/api/debate/today')

export const submitWarmup = (debateId: number, choice: number) =>
  request<Debate>(`/api/debate/${debateId}/warmup`, {
    method: 'POST',
    body: JSON.stringify({ choice }),
  })

export const chooseSide = (debateId: number, believed: Side) =>
  request<Debate>(`/api/debate/${debateId}/side`, {
    method: 'POST',
    body: JSON.stringify({ believed }),
  })

export const submitArgument = (debateId: number, stage: DebateStage, argument: string) =>
  request<Debate>(`/api/debate/${debateId}/argue`, {
    method: 'POST',
    body: JSON.stringify({ stage, argument }),
  })
