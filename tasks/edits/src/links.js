export function pageCount(total, size) {
  return Math.ceil(total / size)
}

export function encodeTags(tags) {
  return new URLSearchParams(tags.map(tag => ["tag", tag])).toString()
}

export function slug(text) {
  return text.trim().toLowerCase().replaceAll(" ", "-")
}
