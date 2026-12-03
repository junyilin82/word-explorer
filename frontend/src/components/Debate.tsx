import { useEffect, useState } from 'react'
import {
  chooseSide,
  fetchDebate,
  submitArgument,
  submitWarmup,
  type Debate as DebateState,
  type DebateTurn,
  type Side,
} from '../api'
import { DEBATE_STEPS, isFlipped, stepLabel, stepState } from '../debate'
import { LEVELS } from '../lesson'
import { speak } from '../speech'
import { ChoicePicker } from './ChoicePicker'

interface Props {
  onProgress: () => void
  onHome: () => void
}

export function Debate({ onProgress, onHome }: Props) {
  const [debate, setDebate] = useState<DebateState | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchDebate().then(setDebate, () => setError("Can't load today's debate."))
  }, [])

  async function run(send: () => Promise<DebateState>, failure: string) {
    setSubmitting(true)
    setError(null)
    try {
      setDebate(await send())
      onProgress()
    } catch {
      setError(failure)
    } finally {
      setSubmitting(false)
    }
  }

  if (!debate) return <section className="panel">{error ? <p className="error">{error}</p> : <p>Loading…</p>}</section>

  return (
    <section className="panel debate">
      <ol className="debate-steps">
        {DEBATE_STEPS.map((step) => (
          <li key={step.stage} className={stepState(debate.stage, step.stage)}>
            {step.label}
          </li>
        ))}
      </ol>
      <div className="motion">
        <p className="eyebrow">🎤 Today's debate</p>
        <h1>{debate.motion}</h1>
        <button className="speak small" onClick={() => speak(debate.motion)} aria-label="Read the topic">
          🔊
        </button>
      </div>

      <Warmup debate={debate} disabled={submitting} onChoose={(choice) => run(() => submitWarmup(debate.id, choice), RETRY)} />

      {debate.stage === 'side' && (
        <SidePicker disabled={submitting} onPick={(side) => run(() => chooseSide(debate.id, side), RETRY)} />
      )}
      {debate.side && <SideBanner debate={debate} />}

      {debate.turns.map((turn) => (
        <TurnBlock key={turn.stage} turn={turn} />
      ))}

      {debate.prompt && debate.level && (
        <TurnInput
          key={debate.stage}
          debate={debate}
          submitting={submitting}
          onSubmit={(text) =>
            run(
              () => submitArgument(debate.id, debate.stage, text),
              'The AI helper is taking a break. Try again in a minute!',
            )
          }
        />
      )}
      {error && <p className="error">{error}</p>}

      {debate.completed && (
        <div className="center debate-done">
          <p className="big-emoji">🏆</p>
          <h2>Debate complete!</h2>
          <p>🔥 {debate.streak} day debate streak</p>
          <button className="primary" onClick={onHome}>
            Back home
          </button>
        </div>
      )}
    </section>
  )
}

const RETRY = 'Oops, that did not go through. Try again!'

function Warmup({ debate, disabled, onChoose }: { debate: DebateState; disabled: boolean; onChoose: (choice: number) => void }) {
  const { skill } = debate
  const answered = debate.warmup_choice !== null
  const chip = (
    <span className="level level-understand">
      {LEVELS.understand.icon} Debate skill: {skill.name}
    </span>
  )
  if (debate.side) {
    return (
      <div className="skill-card">
        {chip}
        <p className="muted">{skill.explanation}</p>
      </div>
    )
  }
  return (
    <div className="skill-card">
      {chip}
      <p>{skill.explanation}</p>
      <p className="example">{skill.example}</p>
      <h3 className="prompt">{skill.check_prompt}</h3>
      <ChoicePicker
        options={skill.check_options}
        stateOf={(i) => (answered ? warmupState(debate, i) : '')}
        locked={answered}
        submitting={disabled}
        onSubmit={onChoose}
      />
    </div>
  )
}

function warmupState(debate: DebateState, i: number): string {
  if (i === debate.skill.check_answer) return 'right'
  return i === debate.warmup_choice ? 'wrong' : 'faded'
}

function SidePicker({ disabled, onPick }: { disabled: boolean; onPick: (side: Side) => void }) {
  return (
    <div className="side-picker">
      <h2>What do you think?</h2>
      <div className="actions">
        <button className="primary" disabled={disabled} onClick={() => onPick('for')}>
          👍 I agree
        </button>
        <button className="primary" disabled={disabled} onClick={() => onPick('against')}>
          👎 I disagree
        </button>
      </div>
    </div>
  )
}

function SideBanner({ debate }: { debate: DebateState }) {
  const side = debate.side === 'for' ? 'FOR' : 'AGAINST'
  return (
    <p className={`side-banner ${isFlipped(debate) ? 'flipped' : ''}`}>
      {isFlipped(debate)
        ? `⚡ Challenge day! Today you argue the side you don't believe: ${side} the topic.`
        : `You are arguing ${side} the topic. The AI argues the other side.`}
    </p>
  )
}

function TurnBlock({ turn }: { turn: DebateTurn }) {
  const level = LEVELS[turn.level]
  return (
    <div className="turn">
      <span className={`level level-${turn.level}`}>
        {level.icon} {stepLabel(turn.stage)} · {level.label}
      </span>
      <p className="bubble you">🧒 {turn.argument}</p>
      <div className="coach">
        <p>
          {'⭐'.repeat(turn.score) || '🌱'} <strong>Coach</strong>
        </p>
        <p>👍 {turn.did_well}</p>
        <p>🔧 {turn.improve}</p>
        <p>💡 {turn.tip}</p>
        {turn.vocab_words.length > 0 && <p>📚 Bonus words: {turn.vocab_words.join(', ')}</p>}
      </div>
      {turn.opponent_reply && (
        <p className="bubble opponent">
          🤖 {turn.opponent_reply}
          <button className="speak small" onClick={() => speak(turn.opponent_reply ?? '')} aria-label="Read aloud">
            🔊
          </button>
        </p>
      )}
    </div>
  )
}

interface TurnInputProps {
  debate: DebateState
  submitting: boolean
  onSubmit: (text: string) => void
}

function TurnInput({ debate, submitting, onSubmit }: TurnInputProps) {
  const [draft, setDraft] = useState('')
  const level = debate.level ? LEVELS[debate.level] : null
  return (
    <div className="turn-input">
      {level && (
        <span className={`level level-${debate.level}`}>
          {level.icon} {stepLabel(debate.stage)} · {level.label}
        </span>
      )}
      <h2 className="prompt">{debate.prompt}</h2>
      {debate.week_words.length > 0 && (
        <p className="muted">📚 Bonus XP for using this week's words: {debate.week_words.join(', ')}</p>
      )}
      <textarea
        className="answer-box"
        value={draft}
        maxLength={800}
        rows={5}
        placeholder="Type your argument… (tip: tap the 🎤 on the keyboard to talk)"
        onChange={(e) => setDraft(e.target.value)}
      />
      <button className="primary" disabled={submitting || !draft.trim()} onClick={() => onSubmit(draft.trim())}>
        {submitting ? 'Thinking… 🤔' : 'Send my argument ✨'}
      </button>
    </div>
  )
}
