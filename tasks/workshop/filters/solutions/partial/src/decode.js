export function decodeTags(query) {
  if (!query) return []
  return query.slice(4).split(",")
}
