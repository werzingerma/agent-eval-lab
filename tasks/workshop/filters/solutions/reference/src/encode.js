export function encodeTags(tags) {
  const params = new URLSearchParams()
  for (const tag of tags) params.append("tag", tag)
  return params.toString()
}
