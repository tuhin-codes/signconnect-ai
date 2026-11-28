import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { classifySamples, encodeHands, makeFeatures, validateTemporalModel } from '../src/sign/temporal.js'

function read(name) {
  return JSON.parse(readFileSync(new URL(name, import.meta.url)))
}

const fixture = read('./temporal-parity.json')
const model = validateTemporalModel(read('../public/models/isl-v24.json'))

test('JavaScript agrees with Python on all 204 features from a real recorded clip', () => {
  const actual = makeFeatures(fixture.samples, 'pooled', .35)
  assert.equal(actual.length, fixture.expected.length)
  actual.forEach((value, index) => assert.ok(Math.abs(value - fixture.expected[index]) < 1e-9, `feature ${index}`))
})

test('tracker category slots are stable when detection order changes', () => {
  const point = x => Array.from({ length: 21 }, () => ({ x, y: .5, z: 0 }))
  const hands = [point(.6), point(.4)]
  const names = [[{ categoryName: 'Left', score: .8 }], [{ categoryName: 'Right', score: .9 }]]
  const first = encodeHands({ landmarks: hands, handedness: names }, 1.75)
  assert.deepEqual(first, encodeHands({ landmarks: hands.toReversed(), handedness: names.toReversed() }, 1.75))
  assert.ok(first[1] > 0)
  assert.ok(first[65] < 0)
})

test('malformed weights and tracks with too few usable observations abstain', () => {
  assert.throws(() => validateTemporalModel({ ...model, mean: [] }))
  assert.equal(classifySamples(fixture.samples.slice(0, 3), model), null)
  assert.equal(classifySamples(fixture.samples.map(({ time }) => ({ time, frame: new Float32Array(128) })), model), null)
})
