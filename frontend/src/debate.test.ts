import { describe, expect, it } from 'vitest'
import type { Debate } from './api'
import { isFlipped, stepLabel, stepState } from './debate'

describe('stepState', () => {
  it('marks earlier steps done and the current one current', () => {
    expect(stepState('rebuttal', 'opening')).toBe('done')
    expect(stepState('rebuttal', 'rebuttal')).toBe('current')
    expect(stepState('rebuttal', 'judge')).toBe('')
  })

  it('marks every step done when the debate is over', () => {
    expect(stepState('done', 'judge')).toBe('done')
  })
})

describe('isFlipped', () => {
  const debate = { side: null, believed_side: null } as Debate

  it('is false before a side is picked', () => {
    expect(isFlipped(debate)).toBe(false)
  })

  it('is true when arguing the side the kid does not believe', () => {
    expect(isFlipped({ ...debate, believed_side: 'for', side: 'against' })).toBe(true)
    expect(isFlipped({ ...debate, believed_side: 'for', side: 'for' })).toBe(false)
  })
})

describe('stepLabel', () => {
  it('names a step for the kid', () => {
    expect(stepLabel('rebuttal')).toBe('Rebuttal')
  })
})
