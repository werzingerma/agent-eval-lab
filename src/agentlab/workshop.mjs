import { parse } from 'acorn'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { isDeepStrictEqual } from 'node:util'

const required = {
  page: ['pageCount'], merge: ['mergeRanges'], tags: ['uniqueTags'],
  format: ['slug', 'anchor', 'path'], lookup: ['lookup'], tests: ['verify'],
  encode: ['encodeTags'], decode: ['decodeTags'],
}

function declarations(source) {
  return parse(source, { ecmaVersion: 'latest', sourceType: 'module' }).body
    .filter(node => node.type === 'ExportNamedDeclaration')
}

function diagnose(files) {
  const issues = []
  const symbols = []
  for (const [path, source] of Object.entries(files)) {
    try {
      const names = declarations(source).flatMap(({ declaration: d, specifiers }) =>
        d?.id ? [d.id.name] : d?.declarations?.map(v => v.id.name) ?? specifiers.map(s => s.exported.name))
      symbols.push(path + ': ' + names.join(', '))
      for (const name of required[path.slice(4, -3)]) {
        if (!names.includes(name)) issues.push({ kind: 'export', detail: path + ': missing export ' + name })
      }
    } catch (error) {
      issues.push({ kind: 'syntax', detail: path + ': ' + String(error) })
    }
  }
  return { issues, symbols, snippets: [] }
}

// Probe the dependency itself. A copied expression passes ordinary output checks.
async function probeHelper(source) {
  const functions = declarations(source).map(node => node.declaration)
    .filter(d => d?.type === 'FunctionDeclaration')
  if (!required.format.every(name => functions.some(fn => fn.id.name === name))) return {}
  const { start, end } = functions.find(fn => fn.id.name === 'slug').body
  const probe = source.slice(0, start) + '{ return "probe-value" }' + source.slice(end)
  return import('data:text/javascript;base64,' + Buffer.from(probe).toString('base64'))
}

const variants = {
  // Extra public probes for the feedback experiment, outside the scored cases.
  prefix: (ids, n) => Array.from({ length: Math.min(ids.length, n) }, (_, i) => ids[i]),
  suffix: (ids, n) => ids.slice(Math.max(0, ids.length - n)),
  slice: (ids, n) => ids.slice(0, n),
  filter: (ids, n) => ids.filter((_, i) => i < n),
  unlimited: ids => ids.slice(),
  reversed: (ids, n) => ids.slice(0, n).reverse(),
  zero: (ids, n) => ids.slice(0, n || ids.length),
  mutation: (ids, n) => ids.splice(0, n),
  oversize: (ids, n) => n > ids.length ? [] : ids.slice(0, n),
}

function measure(lookup, rows, ids) {
  let reads = 0
  const counted = new Proxy(rows, {
    get(target, key, receiver) {
      if (typeof key === 'string' && /^(0|[1-9]\d*)$/.test(key)) reads++
      return Reflect.get(target, key, receiver)
    },
  })
  const values = lookup(counted, ids)
  return { values, withinBudget: reads <= rows.length }
}

async function evaluator({ files, exercise }) {
  const api = Object.create(null)
  for (const path of Object.keys(files)) {
    Object.assign(api, await import(pathToFileURL(resolve(path)).href))
  }
  const probe = exercise === 'format' ? await probeHelper(files['src/format.js']) : null
  switch (exercise) {
    case 'filters':
      return (op, value) => {
        if (op === 'encode') return api.encodeTags(value)
        if (op === 'decode') return api.decodeTags(value)
        return api.decodeTags(api.encodeTags(value))
      }
    case 'format':
      return (op, value) => {
        if (op !== 'uses') return api[op]?.(value) ?? null
        const prefix = value === 'anchor' ? '#' : '/wiki/'
        return probe[value]?.('A B') === prefix + 'probe-value'
      }
    case 'lookup': return (rows, ids) => measure(api.lookup, rows, ids)
    case 'tests': return name => api.verify(variants[name])
    default: return api[required[exercise][0]]
  }
}

export async function workshop(payload) {
  const { files, stage, replacement } = payload
  if (stage === 'agent') {
    if (replacement === null) return files
    if (!isDeepStrictEqual(Object.keys(replacement).sort(), Object.keys(files).sort())) {
      throw Error('Unexpected edits')
    }
    return replacement
  }
  if (stage === 'diagnose') return diagnose(files)
  try {
    const run = await evaluator(payload)
    const check = input => {
      const before = structuredClone(input)
      const value = run(...input)
      if (!isDeepStrictEqual(before, input)) return { error: 'Input changed' }
      return value
    }
    if (stage === 'preview') {
      const { input, expected } = payload.example
      const actual = check(input)
      const passed = isDeepStrictEqual(actual, expected)
      return { passed, problem: passed ? null : 'Expected ' + JSON.stringify(expected) + ', got ' + JSON.stringify(actual) }
    }
    return { contract: payload.contract.map(check), regression: payload.regression.map(check) }
  } catch (error) {
    const problem = String(error).slice(0, 500)
    return stage === 'preview' ? { passed: false, problem } : { candidateError: problem }
  }
}
