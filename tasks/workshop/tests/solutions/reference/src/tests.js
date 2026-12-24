export function verify(take) {
  for (const limit of [0, 2, 5]) {
    const ids = [7, 3, 5]
    const expected = ids.slice(0, limit)
    const result = take(ids, limit)
    if (JSON.stringify(result) !== JSON.stringify(expected)) return false
    if (JSON.stringify(ids) !== "[7,3,5]") return false
  }
  return true
}
