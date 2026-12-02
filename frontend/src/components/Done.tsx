import type { Progress, Today } from '../api'
import { countCorrect } from '../lesson'
import { StatsBar } from './StatsBar'

interface Props {
  today: Today
  progress: Progress
  onHome: () => void
}

export function Done({ today, progress, onHome }: Props) {
  const correct = countCorrect(today.questions)
  const total = today.questions.length

  return (
    <section className="panel center">
      <p className="big-emoji">{correct === total ? '🏆' : '🎉'}</p>
      <h1>Lesson complete!</h1>
      <p className="score">
        {correct} / {total} correct
      </p>
      <StatsBar progress={progress} />
      <p>Today you learned:</p>
      <ul className="chips">
        {today.words.map((w) => (
          <li key={w.word} className="chip">
            {w.word}
          </li>
        ))}
      </ul>
      <button className="primary" onClick={onHome}>
        Back home
      </button>
    </section>
  )
}
