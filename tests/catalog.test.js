import assert from 'node:assert/strict'
import test from 'node:test'
import { catalog, labelFor, planSigns } from '../src/sign/catalog.js'

const available = new Set(Object.keys(catalog))

test('whole words, multiword aliases, order and repetition', () => {
  assert.deepEqual(planSigns('Nothing, thank you! HELLO hello.', 'en-IN', available),
    { signs: ['THANKS', 'HELLO', 'HELLO'], unknown: ['Nothing'] })
})

test('Hindi and Telugu work with combining marks and unmatched text', () => {
  assert.deepEqual(planSigns('नमस्ते, माफ़ कीजिए', 'hi-IN', available),
    { signs: ['HELLO', 'SORRY'], unknown: [] })
  assert.deepEqual(planSigns('ఈ రోజు, దయచేసి, కొత్త పదం', 'te-IN', available),
    { signs: ['TODAY', 'PLEASE'], unknown: ['కొత్త', 'పదం'] })
  assert.equal(labelFor('THANKS', 'te-IN'), 'ధన్యవాదాలు')
})

test('the selected display vocabulary limits the available output', () => {
  assert.deepEqual(planSigns('Yes. Thank you.', 'en-IN', new Set(['THANKS'])),
    { signs: ['THANKS'], unknown: ['Yes'] })
})

test('recorded library covers 103 glosses with playable files and localized aliases', async () => {
  const { recordedSigns } = await import('../src/sign/recordings.js')
  const { stat } = await import('node:fs/promises')
  assert.equal(recordedSigns.size, 103)
  assert.deepEqual(planSigns('शुभ रात्रि रात', 'hi-IN', recordedSigns), { signs: ['GOODNIGHT', 'NIGHT'], unknown: [] })
  for (const sign of recordedSigns) {
    const file = await stat(new URL(`../public/signs/${sign}.mp4`, import.meta.url))
    assert.ok(file.size > 1000, sign)
  }
  assert.deepEqual(planSigns('मेरी माँ आने वाला कल', 'hi-IN', recordedSigns),
    { signs: ['MOTHER', 'TOMORROW'], unknown: ['मेरी'] })
  assert.deepEqual(planSigns('సహాయం చేప', 'te-IN', recordedSigns), { signs: ['HELP', 'FISH'], unknown: [] })
})

test('server labels preserve English fallback language and localize mapped glosses', async () => {
  const { formatBackendLabel } = await import('../src/sign/backend.js')
  assert.deepEqual(formatBackendLabel('55.Thankyou', 'te-IN'), { text: 'ధన్యవాదాలు', locale: 'te-IN' })
  assert.deepEqual(formatBackendLabel('3.Fish', 'hi-IN'), { text: 'मछली', locale: 'hi-IN' })
  assert.deepEqual(formatBackendLabel('89.Waiter', 'hi-IN'), { text: 'Waiter', locale: 'en-IN' })
  assert.deepEqual(formatBackendLabel('85.Night', 'hi-IN'), { text: 'रात', locale: 'hi-IN' })
})

test('dictionary finds publisher recordings by localized alias and category', async () => {
  const { searchLibrary, library } = await import('../src/sign/library.js')
  assert.equal(library.length, 103)
  for (const query of ['hospital', 'अस्पताल', 'ఆసుపత్రి']) {
    assert.deepEqual(searchLibrary(query, 'Places', 'en-IN').map(entry => entry.id), ['HOSPITAL'])
  }
  assert.deepEqual(searchLibrary('hospital', 'Objects', 'en-IN'), [])
  assert.deepEqual(planSigns('डॉक्टर बस', 'hi-IN', new Set(library.map(item => item.id))),
    { signs: ['DOCTOR', 'BUS'], unknown: [] })
})
