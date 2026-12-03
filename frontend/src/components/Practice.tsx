import { useState } from 'react'
import { submitAnswer, submitResponse, submitSpelling, type Question } from '../api'
import { canMoveOn, feedbackFor, firstUnfinished, isAnswered, LEVELS } from '../lesson'
import { ChoicePicker } from './ChoicePicker'
import { SpellingAnswer } from './SpellingAnswer'
import { WrittenAnswer } from './WrittenAnswer'

const RETRY = 'Oops, that did not go through. Try again!'

interface Props {
  questions: Question[]
  onAnswered: (question: Question) => void
  onDone: () => void
}

export function Practice({ questions, onAnswered, onDone }: Props) {
  const [index, setIndex] = useState(() => firstUnfinished(questions))
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [exampleShown, setExampleShown] = useState(false)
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

  function next() {
    setExampleShown(false)
    if (isLast) onDone()
    else setIndex(index + 1)
  }

  const feedback = question.kind !== 'written' && isAnswered(question) ? feedbackFor(question) : null
  const feedbackLine = feedback && <p className={`feedback-line ${feedback.good ? 'right' : 'wrong'}`}>{feedback.text}</p>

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
        <ChoicePicker
          key={question.id}
          options={question.options}
          stateOf={(i) => optionState(question, i)}
          locked={question.finished}
          submitting={submitting}
          onSubmit={(choice) => submit(() => submitAnswer(question.id, choice), RETRY)}
        >
          {feedbackLine}
        </ChoicePicker>
      )}
      {question.kind === 'spelling' && feedbackLine}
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
          exampleShown={exampleShown}
          onShowExample={() => setExampleShown(true)}
          onSubmit={(text) =>
            submit(() => submitResponse(question.id, text), 'The AI helper is taking a break. Try again in a minute!')
          }
        />
      )}
      {error && <p className="error">{error}</p>}
      {canMoveOn(question, exampleShown) && (
        <div className="actions">
          <button className="primary" onClick={next}>
            {isLast ? 'Finish 🎉' : 'Next →'}
          </button>
        </div>
      )}
    </section>
  )
}

/** Dots show first tries only, matching the score. */
function dotState(question: Question): string {
  if (question.correct === true) return 'right'
  if (question.correct === false) return 'wrong'
  return ''
}

function optionState(question: Question, i: number): string {
  if (question.chosen === null) return ''
  if (!question.finished) return i === question.chosen ? 'wrong' : ''
  if (i === question.answer) return 'right'
  return i === question.chosen || i === question.retry_chosen ? 'wrong' : 'faded'
}
