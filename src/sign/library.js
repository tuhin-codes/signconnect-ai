import previous from './expanded-recordings.json' with { type: 'json' }
import expansion from './library-v30.json' with { type: 'json' }
import { catalog, labelFor } from './catalog.js'
import { recordedSigns } from './recordings.js'

const includes = new Set(['HELLO-INCLUDE', ...Object.keys(previous).filter(id => previous[id][3].startsWith('include:'))])
const categories = {
  Greetings: ['HELLO', 'WELCOME', 'THANKS', 'SORRY', 'GOODMORNING', 'GOODEVENING', 'GOODNIGHT', 'HOWAREYOU'],
  Time: ['NIGHT', 'AFTERNOON', 'TODAY', 'TOMORROW', 'YESTERDAY', 'SUNDAY', 'MORNING', 'EVENING', 'MONSOON'],
  People: ['STUDENT', 'TEACHER', 'MOTHER', 'FATHER', 'BROTHER', 'BOY', 'GIRL', 'FRIEND'],
  Animals: ['BIRD', 'FISH', 'DOG', 'CAT', 'COW'],
  Colours: ['BLACK'],
}
const group = Object.fromEntries(Object.entries(categories).flatMap(([category, signs]) => signs.map(id => [id, category])))

export const library = [...recordedSigns].map(id => ({
  id, dataset: expansion[id]?.dataset ?? (includes.has(id) ? 'INCLUDE' : 'Amrita SLR'),
  category: expansion[id]?.category ?? group[id] ?? 'Everyday', aliases: catalog[id].slice(0, 3).join('|'),
}))

export function searchLibrary(query, category, language) {
  const terms = query.trim().normalize('NFC').toLocaleLowerCase().split(/\s+/).filter(Boolean)
  return library.filter(entry => (!category || entry.category === category) &&
    terms.every(word => entry.aliases.normalize('NFC').toLocaleLowerCase().includes(word)))
    .sort((a, b) => labelFor(a.id, language).localeCompare(labelFor(b.id, language), language))
}
