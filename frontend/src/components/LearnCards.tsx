import { useState } from 'react'
import type { WordCard } from '../api'
import { speak } from '../speech'

interface Props {
  words: WordCard[]
  onDone: () => void
}

export function LearnCards({ words, onDone }: Props) {
  const [index, setIndex] = useState(0)
  const card = words[index]
  const isLast = index === words.length - 1

  return (
    <section className="panel">
      <p className="eyebrow">
        New word {index + 1} of {words.length}
      </p>
      <div className="card">
        <div className="word-row">
          <h1 className="word">{card.word}</h1>
          <button className="speak" onClick={() => speak(card.word)} aria-label="Say the word">
            🔊
          </button>
        </div>
        <p className="pos">{card.part_of_speech}</p>
        <p className="meaning">{card.meaning}</p>
        <blockquote className="example">
          “{card.example}”
          <button className="speak small" onClick={() => speak(card.example)} aria-label="Read the sentence">
            🔊
          </button>
        </blockquote>
      </div>
      <div className="actions">
        {index > 0 && (
          <button className="secondary" onClick={() => setIndex(index - 1)}>
            ← Back
          </button>
        )}
        <button className="primary" onClick={isLast ? onDone : () => setIndex(index + 1)}>
          {isLast ? "Let's practice! 🚀" : 'Next word →'}
        </button>
      </div>
    </section>
  )
}
