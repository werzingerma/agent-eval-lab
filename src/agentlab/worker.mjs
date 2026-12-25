// Both stages receive fresh input over stdin. No test verdicts are computed here.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

const payload = JSON.parse(readFileSync(0, 'utf8'))
if (!['agent', 'preview', 'evaluate', 'diagnose', 'splice'].includes(payload.stage)) throw Error('Unknown stage')
mkdirSync('src')
mkdirSync('data')
for (const [path, content] of Object.entries(payload.files)) {
  if (!/^(src\/[a-z]+\.js|data\/[a-z]+\.json)$/.test(path)) throw Error('Unexpected file')
  writeFileSync(path, content, { flag: 'wx' })
}

function control() {
  writeFileSync('prompt.md', payload.prompt)
  if (payload.replacement !== null) writeFileSync('src/release.js', payload.replacement)
  return readFileSync('src/release.js', 'utf8')
}

async function evaluate() {
  const load = name => import(pathToFileURL(resolve('src', name)).href)
  const { buildKeywordIndex, keywordSearch } = await load('keyword.js')
  const engine = buildKeywordIndex(JSON.parse(readFileSync('data/corpus.json', 'utf8')))
  const empty = buildKeywordIndex([])
  try {
    const { completeEmpty } = await load('release.js')
    if (payload.stage === 'preview') {
      const { ids, alternative } = completeEmpty(engine, 'F1-Score', 'full', [])
      const passed = Array.isArray(ids) && ids.length > 0 && alternative === 'F1'
      return { passed, problem: passed ? null : 'Expected hits and alternative F1 for F1-Score' }
    }
    return runCases(engine, empty, keywordSearch, completeEmpty)
  } catch (error) {
    const problem = String(error).slice(0, 500)
    return payload.stage === 'preview' ? { passed: false, problem } : { candidateError: problem }
  }
}

function runCases(engine, empty, keywordSearch, completeEmpty) {
  return {
    contract: payload.contract.map(({ query, profile, before, emptyIndex }) => ({
      result: completeEmpty(emptyIndex ? empty : engine, query, profile, before),
      input: before,
    })),
    regression: payload.regression.map(query => {
      const initial = keywordSearch(engine, query, 'full')
      return completeEmpty(engine, query, 'full', initial).ids.slice(0, 5)
    }),
  }
}

async function run() {
  if (payload.exercise === 'edits') {
    const { edits } = await import('./edits.mjs')
    return edits(payload)
  }
  if (payload.exercise) {
    const { workshop } = await import('./workshop.mjs')
    return workshop(payload)
  }
  if (payload.stage === 'diagnose') {
    const { diagnose } = await import('./diagnostics.mjs')
    return diagnose(payload.files, payload.prompt)
  }
  return payload.stage === 'agent' ? control() : evaluate()
}

const result = await run()
process.stdout.write(JSON.stringify({ node: process.version, result }))
