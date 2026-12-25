export function decodeTags(query) {
  return new URLSearchParams(query).getAll("tag")
}

export function uniqueTags(input) {
  const tags = new Map()
  for (const tag of input.map(s => s.trim()).filter(Boolean)) {
    const key = tag.toLowerCase()
    if (!tags.has(key)) tags.set(key, tag)
  }
  return [...tags.values()]
}

export function lookup(rows, ids) {
  const index = new Map()
  for (const row of rows) {
    if (!index.has(row.id)) index.set(row.id, row.title)
  }
  return ids.map(id => index.get(id) ?? null)
}
