export function pageCount(total, size) {
  return Math.max(1, Math.ceil(total / size))
}
