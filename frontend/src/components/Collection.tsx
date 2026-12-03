import { useEffect, useState } from 'react'
import { fetchCollection, type Collection as CollectionData } from '../api'
import { BADGE_ART } from '../badgeArt'
import { speak } from '../speech'
import { PixelBadge } from './PixelBadge'

export function Collection() {
  const [data, setData] = useState<CollectionData | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchCollection().then(setData, () => setError("Couldn't load your collection."))
  }, [])

  if (error) return <section className="panel"><p className="error">{error}</p></section>
  if (!data) return <section className="panel"><p>Loading…</p></section>

  const earned = data.badges.filter((b) => b.earned).length
  return (
    <>
      <section className="panel">
        <h1>🏅 My Badges</h1>
        <p className="muted">
          {earned} of {data.badges.length} earned
        </p>
        <div className="badge-grid">
          {data.badges.map((b) => (
            <div key={b.id} className={`badge ${b.earned ? 'earned' : 'locked'}`}>
              {BADGE_ART[b.id] ? (
                <PixelBadge art={BADGE_ART[b.id]} label={b.earned ? b.title : `${b.title} (locked)`} />
              ) : (
                <span className="badge-icon">{b.earned ? b.icon : '🔒'}</span>
              )}
              <strong>{b.title}</strong>
              <span className="muted">{b.description}</span>
            </div>
          ))}
        </div>
      </section>
      <section className="panel">
        <h1>📖 My Words</h1>
        {data.words.length === 0 ? (
          <p>Finish your first lesson to start your collection!</p>
        ) : (
          <ul className="word-list">
            {data.words.map((w) => (
              <li key={w.word} className="word-item">
                <div className="word-item-head">
                  <strong>{w.word}</strong>
                  <span className="muted">
                    {w.part_of_speech} · grade {w.grade}
                  </span>
                  <button className="speak small" onClick={() => speak(w.word)} aria-label={`Say ${w.word}`}>
                    🔊
                  </button>
                </div>
                <p>{w.meaning}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  )
}
