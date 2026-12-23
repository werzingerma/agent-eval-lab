import MiniSearch from 'minisearch'

// Match the two UIs at werzingerma.github.io, including their different title weights.
export const profiles = {
  full: { title: 3, limit: Infinity },
  home: { title: 4, limit: 3 },
}

export function buildIndex(documents) {
  const index = new MiniSearch({ fields: ['title', 'topic', 'summary', 'body', 'name'] })
  index.addAll(documents)
  return index
}

export function search(index, query, profile = 'full') {
  if (!Object.hasOwn(profiles, profile)) throw new Error('Unbekannte Suchansicht')
  const { title, limit } = profiles[profile]
  if (!query.trim()) return []
  return index
    .search(query.trim(), { prefix: true, boost: { title }, combineWith: 'AND' })
    .slice(0, limit)
    .map((result) => result.id)
}
