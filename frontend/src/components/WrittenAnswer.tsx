import { useState } from 'react'
import type { Question } from '../api'

interface Props {
  question: Question
  submitting: boolean
  exampleShown: boolean
  onSubmit: (text: string) => void
  onShowExample: () => void
}

export function WrittenAnswer({ question, submitting, exampleShown, onSubmit, onShowExample }: Props) {
  const [draft, setDraft] = useState(question.response ?? '')
  const [revising, setRevising] = useState(false)
  const answered = question.response !== null
  const editing = !answered || revising

  function submit() {
    onSubmit(draft.trim())
    setRevising(false)
  }

  return (
    <div className="written">
      {answered && (
        <Attempt text={question.response ?? ''} score={question.score} feedback={question.feedback} />
      )}
      {question.retry_response !== null && (
        <Attempt text={question.retry_response} score={question.retry_score} feedback={question.retry_feedback} />
      )}
      {editing ? (
        <>
          <textarea
            className="answer-box"
            value={draft}
            maxLength={600}
            rows={4}
            placeholder="Type your answer here… (tip: tap the 🎤 on the keyboard to talk)"
            onChange={(e) => setDraft(e.target.value)}
          />
          <button className="primary" disabled={submitting || !draft.trim()} onClick={submit}>
            {submitting ? 'Thinking… 🤔' : revising ? 'Check my new answer ✨' : 'Check my answer ✨'}
          </button>
        </>
      ) : (
        question.can_retry &&
        !exampleShown && (
          <div className="actions">
            <button className="secondary" onClick={onShowExample}>
              Show me an example 💡
            </button>
            <button className="primary" onClick={() => setRevising(true)}>
              Try again ✍️
            </button>
          </div>
        )
      )}
      {answered && (!question.can_retry || exampleShown) && question.example_answer && (
        <p className="example">
          💡 <strong>A great answer:</strong> {question.example_answer}
        </p>
      )}
    </div>
  )
}

function Attempt({ text, score, feedback }: { text: string; score: number | null; feedback: string | null }) {
  return (
    <div className={`attempt ${score ? 'right' : 'wrong'}`}>
      <p className="written-response">{text}</p>
      <p>
        {'⭐'.repeat(score ?? 0)} {feedback}
      </p>
    </div>
  )
}
