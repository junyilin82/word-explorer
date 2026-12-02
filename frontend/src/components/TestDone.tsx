import type { WeeklyTest } from '../api'
import { levelChange } from '../lesson'

interface Props {
  test: WeeklyTest
  onHome: () => void
}

export function TestDone({ test, onHome }: Props) {
  const percent = Math.round(test.score_percent ?? 0)
  const change = levelChange(test)

  return (
    <section className="panel center">
      <p className="big-emoji">{percent >= 85 ? '🏆' : percent >= 60 ? '🌟' : '💪'}</p>
      <h1>Weekly test done!</h1>
      <p className="score">You scored {percent}%</p>
      {change === 'up' && (
        <p className="level-up">🚀 Level up! Next week you'll explore grade {test.current_grade} words.</p>
      )}
      {change === 'down' && (
        <p className="level-note">Next week we'll practice grade {test.current_grade} words to build your power. 💪</p>
      )}
      <button className="primary" onClick={onHome}>
        Back home
      </button>
    </section>
  )
}
