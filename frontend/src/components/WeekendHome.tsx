import type { Progress, Week } from '../api'
import { CatchUp } from './CatchUp'
import { StatsBar } from './StatsBar'

interface Props {
  week: Week
  progress: Progress
  onBlitz: () => void
  onTest: () => void
  onCatchUp: (day: string) => void
}

export function WeekendHome({ week, progress, onBlitz, onTest, onCatchUp }: Props) {
  const test = week.test
  const testLabel = test?.completed ? 'See my results' : test ? 'Keep going →' : 'Start the test 📝'

  return (
    <section className="panel center">
      <h1>Weekend Challenge 🏆</h1>
      <StatsBar progress={progress} />
      <p>This week you learned {week.words.length} words:</p>
      <ul className="chips">
        {week.words.map((w) => (
          <li key={w.word} className="chip">
            {w.word}
          </li>
        ))}
      </ul>
      <CatchUp days={week.catch_up_days} onCatchUp={onCatchUp} />
      <div className="challenge-grid">
        <div className="challenge">
          <h2>⚡ Word Blitz</h2>
          <p>60 seconds. How many can you get?</p>
          {week.blitz_best !== null && <p className="muted">Best: {week.blitz_best}</p>}
          <button className="primary" onClick={onBlitz}>
            Play
          </button>
        </div>
        <div className="challenge">
          <h2>📝 Weekly Test</h2>
          <p>Show what you know about this week's words.</p>
          {test?.completed && <p className="muted">Score: {Math.round(test.score_percent ?? 0)}%</p>}
          <button className="primary" onClick={onTest}>
            {testLabel}
          </button>
        </div>
      </div>
    </section>
  )
}
