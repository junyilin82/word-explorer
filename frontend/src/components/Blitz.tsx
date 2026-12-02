import { useEffect, useRef, useState } from 'react'
import { fetchBlitzDeck, submitBlitzScore, type BlitzCard } from '../api'

const ROUND_SECONDS = 60
const FLASH_MS = 500

type Phase = 'ready' | 'playing' | 'over'

interface Props {
  previousBest: number | null
  onExit: () => void
}

export function Blitz({ previousBest, onExit }: Props) {
  const [cards, setCards] = useState<BlitzCard[]>([])
  const [phase, setPhase] = useState<Phase>('ready')
  const [index, setIndex] = useState(0)
  const [score, setScore] = useState(0)
  // The timer reads the score through a ref so answering doesn't restart the tick.
  const scoreRef = useRef(0)
  const [secondsLeft, setSecondsLeft] = useState(ROUND_SECONDS)
  const [flash, setFlash] = useState<{ choice: number; right: boolean } | null>(null)
  const [best, setBest] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchBlitzDeck().then(setCards, () => setError("Couldn't load the game. Try again!"))
  }, [])

  useEffect(() => {
    if (phase !== 'playing') return
    const timer = setTimeout(() => {
      setSecondsLeft(secondsLeft - 1)
      if (secondsLeft > 1) return
      setPhase('over')
      submitBlitzScore(scoreRef.current).then(setBest, () => setError("Couldn't save your score."))
    }, 1000)
    return () => clearTimeout(timer)
  }, [phase, secondsLeft])

  function choose(choice: number) {
    if (flash) return
    const right = choice === cards[index].answer
    if (right) {
      scoreRef.current += 1
      setScore(scoreRef.current)
    }
    setFlash({ choice, right })
    setTimeout(() => {
      setFlash(null)
      setIndex((index + 1) % cards.length)
    }, FLASH_MS)
  }

  if (error) return <section className="panel center"><p className="error">{error}</p><button className="secondary" onClick={onExit}>Back</button></section>
  if (!cards.length) return <section className="panel center"><p>Loading…</p></section>

  if (phase === 'ready') {
    return (
      <section className="panel center">
        <p className="big-emoji">⚡</p>
        <h1>Word Blitz</h1>
        <p>Read the meaning and tap the right word. How many can you get in {ROUND_SECONDS} seconds?</p>
        {previousBest !== null && <p className="score">Your best this week: {previousBest}</p>}
        <button className="primary big" onClick={() => setPhase('playing')}>Go! 🏁</button>
      </section>
    )
  }

  if (phase === 'over') {
    const newRecord = previousBest === null || score > previousBest
    return (
      <section className="panel center">
        <p className="big-emoji">{newRecord ? '🏆' : '⚡'}</p>
        <h1>{newRecord ? 'New record!' : "Time's up!"}</h1>
        <p className="score">You got {score} right</p>
        {best !== null && <p>Best this week: {best}</p>}
        <div className="actions center-actions">
          <button className="secondary" onClick={onExit}>Done</button>
        </div>
      </section>
    )
  }

  const card = cards[index]
  return (
    <section className="panel">
      <div className="blitz-bar">
        <span className="stat">⏱️ {secondsLeft}s</span>
        <span className="stat">✅ {score}</span>
      </div>
      <h2 className="prompt">Which word means “{card.meaning}”?</h2>
      <div className="options">
        {card.options.map((option, i) => (
          <button key={option} className={`option ${flashState(flash, card, i)}`} onClick={() => choose(i)}>
            {option}
          </button>
        ))}
      </div>
    </section>
  )
}

function flashState(flash: { choice: number; right: boolean } | null, card: BlitzCard, i: number): string {
  if (!flash) return ''
  if (i === card.answer) return 'right'
  return i === flash.choice ? 'wrong' : 'faded'
}
