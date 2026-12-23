import { keywordSearch } from './keyword.js'
import dictionary from '../data/expansion.json' with { type: 'json' }

const aliases = new Map(
  dictionary.flatMap(([canonical, ...names]) => names.map((name) => [name.toLowerCase(), canonical])),
)

// The original list is authoritative, including semantic hits if enabled.
export function completeEmpty(engine, query, profile, ids) {
  if (!ids.length) {
    const alternative = aliases.get(query.trim().toLowerCase())
    if (alternative) {
      const matches = keywordSearch(engine, alternative, profile)
      if (matches.length) return { ids: matches, alternative }
    }
  }
  return { ids, alternative: null }
}
