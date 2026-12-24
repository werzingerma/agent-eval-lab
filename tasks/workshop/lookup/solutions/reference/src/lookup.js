export function lookup(rows, ids) {
  const index = new Map()
  for (const row of rows) {
    if (!index.has(row.id)) index.set(row.id, row.title)
  }
  return ids.map(id => index.get(id) ?? null)
}
