export function lookup(rows, ids) {
  return ids.map(id => rows.find(row => row.id === id)?.title ?? null)
}
