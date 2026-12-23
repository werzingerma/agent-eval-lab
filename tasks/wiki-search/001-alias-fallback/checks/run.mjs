// Only the three trusted scripted controls run locally in phase 01.
import { readFileSync } from 'node:fs'
import { isDeepStrictEqual } from 'node:util'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

const load = name => JSON.parse(readFileSync(name, 'utf8'))
const moduleAt = name => import(pathToFileURL(resolve('src', name)).href)
const { buildKeywordIndex, keywordSearch } = await moduleAt('keyword.js')
const { completeEmpty } = await moduleAt('release.js')
const engine = buildKeywordIndex(load('data/corpus.json'))
const empty = buildKeywordIndex([])
const checks = name => load(new URL(name + '.json', import.meta.url))

function evaluate(cases, execute) {
  if (new Set(cases.map(c => c.id)).size !== cases.length) throw Error('Doppelte Fall-ID')
  const failures = []
  for (const c of cases) {
    const { expected, actual } = execute(c)
    if (!isDeepStrictEqual(actual, expected)) {
      failures.push({ id: c.id, query: c.query, expected, actual })
    }
  }
  return { total: cases.length, passed: cases.length - failures.length, failures }
}

const contract = evaluate(checks('contract'), c => {
  const profile = c.profile ?? 'full'
  const original = c.before ?? []
  const input = [...original]
  const ids = c.alias ? keywordSearch(engine, c.alias, profile) : original
  if (c.alias && !ids.length) throw Error('Ungültiger Kontrollfall ' + c.id)
  const result = completeEmpty(c.emptyIndex ? empty : engine, c.query, profile, input)
  return {
    expected: { result: { ids, alternative: c.alias ?? null }, input: original },
    actual: { result, input },
  }
})

const regression = evaluate(checks('regression'), c => {
  const initial = keywordSearch(engine, c.query, 'full')
  const result = completeEmpty(engine, c.query, 'full', initial)
  return { expected: c.expected, actual: result.ids.slice(0, 5) }
})

process.stdout.write(JSON.stringify({ contract, regression }))
