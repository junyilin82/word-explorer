import { useState } from 'react'
import { submitAnswer, submitResponse, submitSpelling, type Question } from '../api'
import { firstUnanswered, isAnswered, LEVELS } from '../lesson'
import { SpellingAnswer } from './SpellingAnswer'

const RETRY = 'Oops, that did not go through. Try again!'

interface Props {
  questions: Question[]
  onAnswered: (question: Question) => void
  onDone: () => void
}

export function Practice({ questions, onAnswered, onDone }: Props) {
  const [index, setIndex] = useState(() => firstUnanswered(questions))
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const question = questions[index]
  const level = LEVELS[question.level]
  const isLast = index + 1 >= questions.length

  async function submit(send: () => Promise<Question>, failure: string) {
    setSubmitting(true)
    setError(null)
    try {
      onAnswered(await send())
    } catch {
      setError(failure)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="panel">
      <div className="progress-dots" aria-label={`Question ${index + 1} of ${questions.length}`}>
        {questions.map((q, i) => (
          <span key={q.id} className={`dot ${dotState(q)} ${i === index ? 'current' : ''}`} />
        ))}
      </div>
      <span className={`level level-${question.level}`}>
        {level.icon} {level.label}
      </span>
      <h2 className="prompt">{question.prompt}</h2>
      {question.kind === 'choice' && (
        <ChoiceOptions
          question={question}
          disabled={submitting}
          onChoose={(choice) => submit(() => submitAnswer(question.id, choice), RETRY)}
        />
      )}
      {question.kind === 'spelling' && (
        <SpellingAnswer
          key={question.id}
          question={question}
          submitting={submitting}
          onSubmit={(text) => submit(() => submitSpelling(question.id, text), RETRY)}
        />
      )}
      {question.kind === 'written' && (
        <WrittenAnswer
          key={question.id}
          question={question}
          submitting={submitting}
          onSubmit={(text) =>
            submit(
              () => submitResponse(question.id, text),
              'The AI helper is taking a break. Try again in a minute!',
            )
          }
        />
      )}
      {error && <p className="error">{error}</p>}
      {isAnswered(question) && (
        <div className={`feedback ${question.correct ? 'right' : 'wrong'}`}>
          <p>{feedbackText(question)}</p>
          <button className="primary" onClick={isLast ? onDone : () => setIndex(index + 1)}>
            {isLast ? 'Finish 🎉' : 'Next →'}
          </button>
        </div>
      )}
    </section>
  )
}

interface ChoiceProps {
  question: Question
  disabled: boolean
  onChoose: (choice: number) => void
}

function ChoiceOptions({ question, disabled, onChoose }: ChoiceProps) {
  return (
    <div className="options">
      {question.options.map((option, i) => (
        <button
          key={option}
          className={`option ${optionState(question, i)}`}
          disabled={isAnswered(question) || disabled}
          onClick={() => onChoose(i)}
        >
          {option}
        </button>
      ))}
    </div>
  )
}

interface WrittenProps {
  question: Question
  submitting: boolean
  onSubmit: (text: string) => void
}

function WrittenAnswer({ question, submitting, onSubmit }: WrittenProps) {
  const [draft, setDraft] = useState('')

  if (question.response !== null) {
    return <p className="written-response">{question.response}</p>
  }
  return (
    <div className="written">
      <textarea
        className="answer-box"
        value={draft}
        maxLength={600}
        rows={4}
        placeholder="Type your answer here… (tip: tap the 🎤 on the keyboard to talk)"
        onChange={(e) => setDraft(e.target.value)}
      />
      <button className="primary" disabled={submitting || !draft.trim()} onClick={() => onSubmit(draft.trim())}>
        {submitting ? 'Thinking… 🤔' : 'Check my answer ✨'}
      </button>
    </div>
  )
}

function feedbackText(question: Question): string {
  if (question.kind === 'written') {
    return `${'⭐'.repeat(question.score ?? 0)} ${question.feedback ?? ''}`.trim()
  }
  if (question.kind === 'spelling') {
    return question.correct ? 'Perfect spelling! ⭐' : 'Almost! The red letters are the tricky ones. ✏️'
  }
  return question.correct ? 'Great job! ⭐' : 'Not quite — the green one is right. You got this! 💪'
}

function dotState(question: Question): string {
  if (question.correct === true) return 'right'
  if (question.correct === false) return 'wrong'
  return ''
}

function optionState(question: Question, i: number): string {
  if (question.chosen === null) return ''
  if (i === question.answer) return 'right'
  return i === question.chosen ? 'wrong' : 'faded'
}
