// Static inspection only. Never resolve a candidate path against the host filesystem.
import { parse } from 'acorn'
import { posix } from 'node:path'

const target = 'src/release.js'
const options = { ecmaVersion: 'latest', sourceType: 'module', locations: true }
const relative = path => {
  const name = posix.relative(posix.dirname(target), path)
  return name.startsWith('.') ? name : './' + name
}

// The snapshot uses top-level named functions and constants.
function indexModule(code) {
  const exports = new Map()
  const functions = new Map()
  for (const statement of parse(code, options).body) {
    const named = statement.type === 'ExportNamedDeclaration'
    const decl = named ? statement.declaration : statement
    if (decl?.type === 'FunctionDeclaration') {
      functions.set(decl.id.name, decl)
      if (named) exports.set(decl.id.name, decl)
    }
    if (named && decl?.type === 'VariableDeclaration') {
      for (const item of decl.declarations) exports.set(item.id.name, item)
    }
    if (named) {
      for (const spec of statement.specifiers) exports.set(spec.exported.name, spec)
    }
    if (statement.type === 'ExportDefaultDeclaration') exports.set('default', statement)
  }
  return { exports, functions }
}

export function diagnose(files, prompt) {
  const code = files[target]
  const words = new Set((prompt + '\n' + code).match(/[a-zA-Z_$][\w$]*/g) ?? [])
  const modules = new Map()
  const symbols = []
  const snippets = []
  const issues = []
  for (const [file, text] of Object.entries(files)) {
    if (file === target || !file.startsWith('src/') || !file.endsWith('.js')) continue
    const index = indexModule(text)
    modules.set(file, index)
    for (const [name, node] of index.exports) {
      if (!words.has(name)) continue
      const signature = node.body ? text.slice(node.start, node.body.start).trim() : name
      symbols.push(`import { ${name} } from '${relative(file)}' // ${signature}`)
      if (node.end - node.start <= 450) snippets.push(text.slice(node.start, node.end))
    }
    for (const name of index.functions.keys()) {
      if (words.has(name) && !index.exports.has(name)) symbols.push(`${name} is private in ${file}`)
    }
  }
  const dictionary = 'data/expansion.json'
  if (Object.hasOwn(files, dictionary) && words.has('expansion')) {
    symbols.push(`import data from '${relative(dictionary)}' with { type: 'json' }`)
    snippets.push('First JSON array item: ' + JSON.stringify(JSON.parse(files[dictionary])[0]).slice(0, 250))
  }

  function issue(kind, detail) {
    if (issues.length < 8) issues.push({ kind, detail: detail.slice(0, 250) })
  }
  try {
    const tree = parse(code, options)
    for (const node of tree.body) {
      if (node.type !== 'ImportDeclaration') continue
      const specifier = node.source.value
      if (!specifier.startsWith('.')) {
        if (!['minisearch', '@orama/stemmers/german'].includes(specifier)) {
          issue('path', `Unavailable dependency: ${specifier}`)
        }
        continue
      }
      const path = posix.join(posix.dirname(target), specifier)
      if (!Object.hasOwn(files, path) || path === target) {
        const hint = modules.has(path + '.js') ? ' Use ' + relative(path + '.js') : ''
        issue('path', `No such module: ${specifier}.${hint}`)
        continue
      }
      const json = path.endsWith('.json')
      const type = node.attributes?.find(a => (a.key.name ?? a.key.value) === 'type')?.value.value
      if (json && type !== 'json') issue('attribute', `${specifier} needs with { type: 'json' }`)
      if (!json && type) issue('attribute', `Remove type attribute on ${specifier}`)
      for (const spec of node.specifiers) {
        if (spec.type === 'ImportNamespaceSpecifier') continue
        const name = spec.imported?.name ?? spec.imported?.value ?? 'default'
        if (json ? name !== 'default' : !modules.get(path)?.exports.has(name)) {
          issue('export', `${specifier} has no export named ${name}`)
        }
      }
    }
    const named = tree.body.some(node => node.type === 'ExportNamedDeclaration' && (
      node.declaration?.id?.name === 'completeEmpty' ||
      node.declaration?.declarations?.some(decl => decl.id.name === 'completeEmpty') ||
      node.specifiers.some(spec => spec.exported.name === 'completeEmpty')
    ))
    if (!named) issue('export', 'Missing named export completeEmpty')
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error
    const line = code.split('\n')[error.loc.line - 1] ?? ''
    issue('syntax', error.message + ' near ' + line.slice(0, 140))
  }
  return { issues, symbols, snippets }
}
