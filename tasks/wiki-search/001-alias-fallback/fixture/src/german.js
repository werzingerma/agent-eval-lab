import { stemmer } from '@orama/stemmers/german'

// Keep "nicht", "kein" and "ohne". Negation can change the intent of a support question.
const stopwords = new Set(
  `
  aber am an als also auch auf aus bei beim bin bis bist da damit dann das dass dem den der des die dies diese
  diesen dieser dieses dir doch du durch ein eine einem einen einer eines er es etwas euch für habe haben
  hat hätte ich ihm ihn ihr ihre ihren im in ins ist kann können könnte man mehr mein meine meinem meinen
  meiner mich mir mit muss möchte nach noch nun nur ob oder sich sie sind so soll sollen sollte um und
  eigentlich funktioniert passiert sein uns unter vom von vor wann warum was welche welchem welchen welcher welches wenn wer werde werden wie
  wir wird wo zu zum zur zwischen the of a an and for with is how to
`
    .trim()
    .split(/\s+/),
)

// Each line is a concept, not a document ID. A phrase consumes all its words together.
const concepts = [
  ['lernrate', 'learning rate', 'schrittweite', 'lernraten'],
  ['overfitting', 'überanpassung'],
  ['underfitting', 'unteranpassung'],
  ['gradientenabstieg', 'gradient descent'],
  ['entscheidungsbaum', 'decision tree'],
  [
    'neuronalesnetz',
    'neural network',
    'neural networks',
    'neuronales netz',
    'neuronale netze',
    'neuronalen netze',
    'neuronalen netzen',
  ],
  ['kreuzvalidierung', 'cross validation'],
  ['datenleckage', 'data leakage'],
  ['kosinusähnlichkeit', 'cosine similarity', 'cosinusähnlichkeit'],
  ['genauigkeit', 'accuracy'],
  ['klassenschieflage', 'class imbalance', 'unbalanced classes', 'imbalanced classes', 'ungleiche klassen'],
  [
    'sprachmodell',
    'large language model',
    'large language models',
    'llm',
    'llms',
    'sprachmodelle',
    'sprachmodells',
    'sprachmodellen',
  ],
  ['kontextfenster', 'context window'],
  ['wortsuche', 'keyword search', 'volltextsuche', 'full text search'],
  ['vektorsuche', 'vector search'],
  ['antwortzeit', 'latenz', 'latency'],
  ['durchsatz', 'throughput'],
  ['temperatur', 'temperature'],
  ['grafikkarte', 'gpu'],
  ['grafikspeicher', 'vram'],
  ['arbeitsspeicher', 'ram'],
  ['dimension', 'dimensions'],
  ['modell', 'model'],
  ['benchmark', 'benchmarking', 'benchmarken'],
  ['zeitüberschreitung', 'timeout', 'timeouts'],
  ['schnittstelle', 'api'],
  ['mandant', 'tenant'],
  ['anfrage', 'request'],
  ['protokollierung', 'logging'],
  ['nebenläufigkeit', 'concurrency'],
  ['datenbank', 'database'],
  ['platzhalter', 'placeholder'],
  ['aufteilen', 'zerlegen'],
  ['nutzer', 'benutzer', 'user'],
]

function words(text) {
  return (
    text
      .normalize('NFKC')
      .toLowerCase()
      .replaceAll('ß', 'ss')
      .match(/[\p{L}\p{N}]+(?:\+\+|#)?/gu) ?? []
  )
}

const dictionary = new Map()
let longest = 1
for (const group of concepts) {
  for (const phrase of group) {
    const tokens = words(phrase)
    longest = Math.max(longest, tokens.length)
    dictionary.set(tokens.join(' '), words(group[0])[0])
  }
}

function canonicalize(tokens, keepOriginal) {
  const result = []
  for (let i = 0; i < tokens.length; ) {
    let n = Math.min(longest, tokens.length - i)
    while (n > 1 && !dictionary.has(tokens.slice(i, i + n).join(' '))) n--
    const phrase = tokens.slice(i, i + n)
    const concept = dictionary.get(phrase.join(' '))
    if (keepOriginal && concept && !phrase.includes(concept)) result.push(...phrase)
    result.push(concept ?? tokens[i])
    i += n
  }
  return result
}

function germanStem(term) {
  if (term.length < 5 || !/^\p{L}+$/u.test(term)) return term
  const stem = stemmer(term)
  // Avoid turning an English noun like "forest" into the stopword "for".
  return stopwords.has(stem) ? term : stem
}

export function analyze(text, { stems, synonyms }, keepOriginal = false) {
  const tokens = synonyms ? canonicalize(words(text), keepOriginal) : words(text)
  const filtered = tokens.filter((term) => !stopwords.has(term))
  return stems ? filtered.map(germanStem) : filtered
}
