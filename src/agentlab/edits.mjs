import { parse } from 'acorn'
import { isDeepStrictEqual } from 'node:util'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

const statements = code => parse(code, { ecmaVersion: 'latest', sourceType: 'module' }).body

function splice({ files, path, name, code }) {
  const target = node => node.type === 'ExportNamedDeclaration' &&
    node.declaration?.type === 'FunctionDeclaration' && node.declaration.id.name === name
  const source = files[path]
  const original = statements(source).find(target)
  if (!original) throw Error('Missing fixture function')
  try {
    const nodes = statements(code).filter(node => node.type !== 'EmptyStatement')
    if (nodes.length !== 1 || !target(nodes[0])) return { invalid: 'expected one named function' }
    const replacement = code.slice(nodes[0].start, nodes[0].end)
    const updated = source.slice(0, original.start) + replacement + source.slice(original.end)
    statements(updated)
    return { updated }
  } catch {
    return { invalid: 'syntax' }
  }
}

export async function edits(payload) {
  if (payload.stage === 'splice') return splice(payload)
  const modules = new Map()
  console.log = () => {}
  for (const path of Object.keys(payload.files)) {
    try {
      modules.set(path, await import(pathToFileURL(resolve(path)).href))
    } catch {
      modules.set(path, null)
    }
  }
  return payload.inputs.map(([path, name, args]) => {
    const api = modules.get(path)
    if (!api) return { error: 'module' }
    if (typeof api[name] !== 'function') return { error: 'export' }
    try {
      const before = structuredClone(args)
      const value = api[name](...args)
      if (!isDeepStrictEqual(before, args)) return { error: 'mutation' }
      if (value === undefined) return { error: 'undefined' }
      return { value: JSON.parse(JSON.stringify(value)) }
    } catch {
      return { error: 'exception' }
    }
  })
}
