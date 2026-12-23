import MiniSearch from 'minisearch'
import { profiles } from './search.js'
import { analyze } from './german.js'

export const stages = ['normalized', 'fuzzy', 'stems', 'synonyms', 'ranked']

function settings(stage) {
  const step = stages.indexOf(stage)
  if (step < 0) throw new Error('Unbekannte Suchstufe: ' + stage)
  return { fuzzy: step >= 1, stems: step >= 2, synonyms: step >= 3, ranked: step >= 4 }
}

export function buildKeywordIndex(documents, stage = 'ranked') {
  const options = settings(stage)
  const vocabulary = new Set()
  const passages = new Map()
  const index = new MiniSearch({
    fields: ['title', 'topic', 'summary', 'body', 'name'],
    tokenize: (text) => {
      const tokens = analyze(text, options, true)
      for (const term of tokens) vocabulary.add(term)
      return tokens
    },
  })
  index.addAll(documents)
  if (options.ranked) {
    for (const { id, title, summary, body, name, topic } of documents) {
      const sections = [[title, summary, body].join(' '), name !== title && name].filter(Boolean)
      passages.set(id, {
        content: sections.map((text) => analyze(text, options, true)),
        topic: analyze(topic ?? '', options, true),
      })
    }
  }
  return { index, vocabulary, options, passages }
}

function canCorrect(term, vocabulary) {
  return term.length >= 5 && term.length <= 40 && /^\p{L}+$/u.test(term) && !vocabulary.has(term)
}

// MiniSearch uses Levenshtein distance. Treat a unique adjacent swap as one typing error.
function swap(term, vocabulary) {
  const alternatives = new Set()
  for (let i = 1; i < term.length; i++) {
    const candidate = term.slice(0, i - 1) + term[i] + term[i - 1] + term.slice(i + 1)
    if (vocabulary.has(candidate)) alternatives.add(candidate)
  }
  return alternatives.size === 1 ? alternatives.values().next().value : term
}

export function keywordTerms({ options, vocabulary }, query) {
  const tokens = analyze(query, options)
  return [
    ...new Set(
      tokens.map((term) => (options.fuzzy && canCorrect(term, vocabulary) ? swap(term, vocabulary) : term)),
    ),
  ]
}

// A shared prefix can produce many different matching words. Count it once per window.
function nearby({ content, topic }, hit, minimum, complete) {
  const queries = [...hit.queryTerms].sort((a, b) => b.length - a.length)
  const keys = new Map(hit.terms.map((word) => [word, queries.find((term) => word.startsWith(term)) ?? word]))
  // A chapter label alone should not suggest every article for a more specific query.
  return (
    content.some((tokens) => inWindow(tokens, keys, minimum)) ||
    (complete && inWindow(topic, keys, hit.queryTerms.length))
  )
}

function inWindow(tokens, keys, minimum) {
  const last = new Map()
  for (let i = 0; i < tokens.length; i++) {
    const key = keys.get(tokens[i])
    if (!key) continue
    last.set(key, i)
    if (last.size >= minimum) {
      for (const [k, pos] of last) if (i - pos >= 60) last.delete(k)
      if (last.size >= minimum) return true
    }
  }
  return false
}

export function isIdentifier(term) {
  return /\p{L}/u.test(term) && /\d/u.test(term)
}

export function rankTerms(engine, terms, profile = 'full') {
  if (!Object.hasOwn(profiles, profile)) throw new Error('Unbekannte Suchansicht')
  const { title, limit } = profiles[profile]
  const { index, vocabulary, options } = engine
  if (!terms.length) return []
  // The terms already went through the same analysis as the indexed text.
  const results = index.search(terms.join(' '), {
    tokenize: (text) => text.split(' '),
    prefix: (term, i) =>
      (term.length >= 3 || (i > 0 && i === terms.length - 1 && term.length === 2)) && !/\d/u.test(term),
    fuzzy: (term) => (options.fuzzy && canCorrect(term, vocabulary) ? 1 : false),
    boost: options.ranked ? { title, name: 2, summary: 1.5, topic: 0.3 } : { title },
    combineWith: options.ranked ? 'OR' : 'AND',
  })
  if (!options.ranked) return results.slice(0, limit).map(({ id, score }) => ({ id, score, coverage: 1 }))
  const minimum = terms.length === 1 ? 1 : Math.max(2, Math.ceil(terms.length * 0.6))
  const identifiers = terms.filter(isIdentifier)
  const accepted = []
  for (const hit of results) {
    const matched = hit.queryTerms.length
    if (matched < minimum || identifiers.some((term) => !hit.queryTerms.includes(term))) continue
    const together =
      minimum === 1 || nearby(engine.passages.get(hit.id), hit, minimum, matched === terms.length)
    if (!together && (matched < terms.length || terms.length === 2)) continue
    const coverage = matched / terms.length
    const boost = matched === terms.length ? 2 : 1
    accepted.push({ id: hit.id, coverage, score: hit.score * coverage ** 2 * boost * (together ? 1.5 : 1) })
  }
  return accepted.sort((a, b) => b.score - a.score).slice(0, limit)
}

export function keywordSearch(engine, query, profile = 'full') {
  return rankTerms(engine, keywordTerms(engine, query), profile).map((hit) => hit.id)
}
