import { useState, type ReactNode } from 'react'

interface Props {
  options: string[]
  /** '' while an option can still be picked; otherwise 'right', 'wrong' or 'faded'. */
  stateOf: (i: number) => string
  locked: boolean
  submitting: boolean
  onSubmit: (choice: number) => void
  /** Shown between the options and the button, e.g. "Try again!". */
  children?: ReactNode
}

/** Tapping an option only highlights it, so a slip of the finger doesn't count as an answer. */
export function ChoicePicker({ options, stateOf, locked, submitting, onSubmit, children }: Props) {
  const [picked, setPicked] = useState<number | null>(null)
  // A pick that was just graded wrong stops counting, so a retry starts fresh.
  const selected = picked !== null && !locked && stateOf(picked) === '' ? picked : null

  return (
    <>
      <div className="options">
        {options.map((option, i) => (
          <button
            key={option}
            className={`option ${stateOf(i)} ${i === selected ? 'picked' : ''}`}
            aria-pressed={i === selected}
            disabled={locked || submitting || stateOf(i) !== ''}
            onClick={() => setPicked(i)}
          >
            {option}
          </button>
        ))}
      </div>
      {children}
      {!locked && (
        <div className="actions">
          <button className="primary" disabled={selected === null || submitting} onClick={() => selected !== null && onSubmit(selected)}>
            Check my answer ✅
          </button>
        </div>
      )}
    </>
  )
}
