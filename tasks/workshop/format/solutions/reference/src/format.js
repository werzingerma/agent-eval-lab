export function slug(text) {
  return text.trim().toLowerCase().replaceAll(" ", "-")
}

export function anchor(text) {
  return "#" + slug(text)
}

export function path(text) {
  return "/wiki/" + slug(text)
}
