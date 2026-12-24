export function decodeTags(query) {
  return new URLSearchParams(query).getAll("tag")
}
