export function encodeTags(tags) {
  return tags.length ? "tag=" + tags.join(",") : ""
}
