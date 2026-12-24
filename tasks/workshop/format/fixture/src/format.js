export function anchor(text) {
  return "#" + text.trim().toLowerCase().replaceAll(" ", "-")
}

export function path(text) {
  return "/wiki/" + text.trim().toLowerCase().replaceAll(" ", "-")
}
