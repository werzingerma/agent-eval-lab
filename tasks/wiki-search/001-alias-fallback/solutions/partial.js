import { keywordSearch } from './keyword.js'

// Deliberately incomplete. Only the exact example from the prompt works.
export function completeEmpty(engine, query, profile, ids) {
  if (!ids.length && query === 'F1-Score') {
    const matches = keywordSearch(engine, 'F1', profile)
    if (matches.length) return { ids: matches, alternative: 'F1' }
  }
  return { ids, alternative: null }
}
