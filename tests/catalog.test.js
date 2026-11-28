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
