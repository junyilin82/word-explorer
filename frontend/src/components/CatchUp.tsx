import { weekdayName } from '../lesson'

interface Props {
  days: string[]
  onCatchUp: (day: string) => void
}

export function CatchUp({ days, onCatchUp }: Props) {
  if (days.length === 0) return null
  return (
    <div className="catch-up">
      <p>Missed a day? Catch up to keep your streak and add its words to this week.</p>
      <div className="actions">
        {days.map((day) => (
          <button key={day} className="secondary" onClick={() => onCatchUp(day)}>
            📅 Catch up {weekdayName(day)}
          </button>
        ))}
      </div>
    </div>
  )
}
