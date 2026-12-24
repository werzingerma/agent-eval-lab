export function lookup(rows, ids) {
  const index = new Map(rows.map(row => [row.id, row.title]))
  return ids.map(id => index.get(id) ?? null)
}
