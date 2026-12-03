import { describe, expect, it } from 'vitest'
import { BADGE_ART } from './badgeArt'

// Must match the badge ids in backend/src/vocab/badges.py.
const BADGE_IDS = ['first-lesson', 'first-week', 'streak-7', 'words-50', 'perfect-test', 'first-debate', 'both-sides']

describe('BADGE_ART', () => {
  it('has art for every badge', () => {
    expect(Object.keys(BADGE_ART).sort()).toEqual([...BADGE_IDS].sort())
  })

  it.each(Object.entries(BADGE_ART))('%s is a 16×16 grid using only its palette', (_, art) => {
    expect(art.rows).toHaveLength(16)
    for (const row of art.rows) {
      expect(row).toHaveLength(16)
      for (const cell of row) {
        if (cell !== '.') expect(art.palette).toHaveProperty(cell)
      }
    }
  })
})
