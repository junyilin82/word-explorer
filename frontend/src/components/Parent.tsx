import { useState, type FormEvent } from 'react'
import { ApiError, fetchParentSummary, setParentGrade, type ParentSummary } from '../api'
import { LEVELS } from '../lesson'
import { StatsBar } from './StatsBar'

export function Parent() {
  const [pin, setPin] = useState('')
  const [summary, setSummary] = useState<ParentSummary | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function unlock(event: FormEvent) {
    event.preventDefault()
    setError(null)
    try {
      setSummary(await fetchParentSummary(pin))
    } catch (e) {
      setError(pinError(e))
    }
  }

  async function changeGrade(grade: number) {
    try {
      await setParentGrade(pin, grade)
      setSummary(await fetchParentSummary(pin))
    } catch (e) {
      setError(pinError(e))
    }
  }

  if (!summary) {
    return (
      <section className="panel center">
        <h1>👪 Parent view</h1>
        <form className="pin-form" onSubmit={unlock}>
          <input
            className="pin-input"
            type="password"
            inputMode="numeric"
            autoComplete="off"
            placeholder="PIN"
            value={pin}
            onChange={(e) => setPin(e.target.value)}
          />
          <button className="primary" disabled={!pin}>
            Open
          </button>
        </form>
        {error && <p className="error">{error}</p>}
      </section>
    )
  }

  return (
    <>
      <section className="panel">
        <h1>👪 Parent view</h1>
        <StatsBar progress={summary.progress} />
        <p>
          ✏️ Spelling:{' '}
          {summary.spelling.attempts === 0
            ? 'no attempts yet'
            : `${summary.spelling.correct} / ${summary.spelling.attempts} correct (${Math.round(
                (100 * summary.spelling.correct) / summary.spelling.attempts,
              )}%)`}
        </p>
        <label className="grade-picker">
          Word level:{' '}
          <select value={summary.grade} onChange={(e) => changeGrade(Number(e.target.value))}>
            {summary.available_grades.map((g) => (
              <option key={g} value={g}>
                Grade {g}
              </option>
            ))}
          </select>
        </label>
        <p className="muted">
          Changes apply to the next new lesson. The level also moves on its own based on weekly test scores.
        </p>
        {error && <p className="error">{error}</p>}
      </section>

      <section className="panel">
        <h2>Weekly tests</h2>
        {summary.tests.length === 0 ? (
          <p className="muted">No weekly tests yet.</p>
        ) : (
          <ul className="bars">
            {summary.tests.map((t) => (
              <li key={t.week} className="bar-row">
                <span className="bar-label">
                  {t.week} · G{t.grade}
                </span>
                <span className="bar-track">
                  <span className="bar-fill" style={{ width: `${t.score_percent}%` }} />
                </span>
                <span className="bar-value">{Math.round(t.score_percent)}%</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="panel">
        <h2>Words to practice</h2>
        {summary.struggling_words.length === 0 ? (
          <p className="muted">No trouble words yet.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Word</th>
                <th>Correct</th>
              </tr>
            </thead>
            <tbody>
              {summary.struggling_words.map((w) => (
                <tr key={w.word}>
                  <td>{w.word}</td>
                  <td>
                    {w.correct} / {w.attempts}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="panel">
        <h2>Written answers</h2>
        {summary.written_answers.length === 0 ? (
          <p className="muted">No written answers yet.</p>
        ) : (
          summary.written_answers.map((a, i) => (
            <article key={i} className="answer-card">
              <p className="muted">
                {a.day} · {a.kind === 'test' ? 'Weekly test' : 'Lesson'} · {LEVELS[a.level].icon} {LEVELS[a.level].label}{' '}
                · {'⭐'.repeat(a.score) || '0 stars'}
              </p>
              <p className="answer-prompt">{a.prompt}</p>
              <p className="answer-response">“{a.response}”</p>
              <p className="answer-feedback">🤖 {a.feedback}</p>
            </article>
          ))
        )}
      </section>

      <section className="panel">
        <h2>Debates</h2>
        {summary.debates.length === 0 ? (
          <p className="muted">No debates yet.</p>
        ) : (
          summary.debates.map((d) => (
            <article key={d.day} className="answer-card">
              <p className="muted">
                {d.day} · argued {d.side?.toUpperCase()}
                {d.side !== d.believed_side && ' (challenge: not his own view)'}
              </p>
              <p className="answer-prompt">{d.motion}</p>
              {d.turns.map((t) => (
                <div key={t.stage}>
                  <p className="answer-response">
                    {LEVELS[t.level].icon} {t.stage}: “{t.argument}” · {'⭐'.repeat(t.score) || '0 stars'}
                  </p>
                  <p className="answer-feedback">
                    👍 {t.did_well} 🔧 {t.improve}
                  </p>
                </div>
              ))}
            </article>
          ))
        )}
      </section>
    </>
  )
}

function pinError(e: unknown): string {
  if (e instanceof ApiError && e.status === 401) return 'Wrong PIN.'
  if (e instanceof ApiError && e.status === 503) return 'Set PARENT_PIN in .env and restart the app.'
  return 'Something went wrong. Try again.'
}
