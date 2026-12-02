import type { Progress } from '../api'

export function StatsBar({ progress }: { progress: Progress }) {
  return (
    <div className="stats">
      <span className="stat" title="Experience points">⭐ {progress.xp} XP</span>
      <span className="stat" title="Days in a row">🔥 {progress.streak} day streak</span>
      <span className="stat" title="Words learned">📖 {progress.words_learned} words</span>
      <span className="stat" title="Word level">🎓 Grade {progress.grade}</span>
    </div>
  )
}
