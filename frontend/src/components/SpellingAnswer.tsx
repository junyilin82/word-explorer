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
  const [draft, setDraft] = useState('')
  const answered = question.response !== null

  useEffect(() => {
    if (!answered) speak(question.word)
  }, [answered, question.word])

  function submit(event: FormEvent) {
    event.preventDefault()
    if (draft.trim()) onSubmit(draft.trim())
  }

  if (answered) {
    return (
      <div className="spelling-result">
        <p className="spelling-word" aria-label={question.word}>
          {spellingDiff(question.response ?? '', question.word).map((letter, i) => (
            <span key={i} className={letter.ok ? '' : 'missed'}>
              {letter.char}
            </span>
          ))}
        </p>
        {!question.correct && <p className="muted">You wrote: {question.response}</p>}
      </div>
    )
  }

  return (
    <form className="spelling" onSubmit={submit}>
      <button type="button" className="secondary" onClick={() => speak(question.word)}>
        🔊 Hear the word
      </button>
      <input
        className="spelling-input"
        value={draft}
        maxLength={40}
        placeholder="Type the word"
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
