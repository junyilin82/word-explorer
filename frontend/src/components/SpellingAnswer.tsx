import { useEffect, useState, type FormEvent } from 'react'
import type { Question } from '../api'
import { spellingDiff } from '../lesson'
import { speak } from '../speech'

interface Props {
  question: Question
  submitting: boolean
  onSubmit: (spelling: string) => void
}

export function SpellingAnswer({ question, submitting, onSubmit }: Props) {
  const answered = question.response !== null

  useEffect(() => {
    if (!answered) speak(question.word)
  }, [answered, question.word])

  if (!answered) {
    return (
      <div className="spelling">
        <button type="button" className="secondary" onClick={() => speak(question.word)}>
          🔊 Hear the word
        </button>
        <SpellingInput placeholder="Type the word" submitting={submitting} onSubmit={onSubmit} />
      </div>
    )
  }

  const stillWrong = question.retry_response !== null && !question.retry_correct
  const latest = question.retry_response ?? question.response ?? ''
  return (
    <div className="spelling">
      <p className="spelling-word" aria-label={question.word}>
        {spellingDiff(latest, question.word).map((letter, i) => (
          <span key={i} className={letter.ok ? '' : 'missed'}>
            {letter.char}
          </span>
        ))}
      </p>
      {question.can_retry && <p className="muted">You wrote: {latest}</p>}
      {question.can_retry && (
        <>
          {stillWrong && <p className="error">Not yet. Look carefully at the word above.</p>}
          <SpellingInput
            key={question.retry_response ?? ''}
            placeholder="Type it correctly"
            submitting={submitting}
            onSubmit={onSubmit}
          />
        </>
      )}
    </div>
  )
}

interface InputProps {
  placeholder: string
  submitting: boolean
  onSubmit: (spelling: string) => void
}

function SpellingInput({ placeholder, submitting, onSubmit }: InputProps) {
  const [draft, setDraft] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    if (draft.trim()) onSubmit(draft.trim())
  }

  return (
    <form className="spelling" onSubmit={submit}>
      <input
        className="spelling-input"
        value={draft}
        maxLength={40}
        placeholder={placeholder}
        // Spelling help would give the answer away.
        autoComplete="off"
        autoCorrect="off"
        autoCapitalize="none"
        spellCheck={false}
        onChange={(e) => setDraft(e.target.value)}
      />
      <button className="primary" disabled={submitting || !draft.trim()}>
        Check ✏️
      </button>
    </form>
  )
}
