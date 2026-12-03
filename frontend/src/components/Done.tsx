import type { Lesson, Progress } from '../api'
import { countCorrect } from '../lesson'
import { StatsBar } from './StatsBar'

interface Props {
  lesson: Lesson
  progress: Progress
  onHome: () => void
}

export function Done({ lesson, progress, onHome }: Props) {
  const correct = countCorrect(lesson.questions)
  const total = lesson.questions.length

  return (
    <section className="panel center">
      <p className="big-emoji">{correct === total ? '🏆' : '🎉'}</p>
      <h1>Lesson complete!</h1>
      <p className="score">
        {correct} / {total} correct
      </p>
      <StatsBar progress={progress} />
      <p>You learned:</p>
      <ul className="chips">
        {lesson.words.map((w) => (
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
