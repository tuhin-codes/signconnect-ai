import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { frameFeatures, frameSize, loadModel, predict } from '../src/sign/inference.js'

const model = loadModel(JSON.parse(readFileSync(new URL('../public/models/isl.json', import.meta.url))))

test('camera and model use consistent hand position and dimensions', () => {
  const right = Array.from({ length: 21 }, () => ({ x: .75, y: .4, z: -.12 }))
  const left = Array.from({ length: 21 }, () => ({ x: .35, y: .6, z: .05 }))
  const frame = frameFeatures([right, left], [{ label: 'Left' }, { label: 'Right' }], 2)
  const reversed = frameFeatures([left, right], [{ label: 'Right' }, { label: 'Left' }], 2)
  assert.deepEqual(frame, reversed)
  assert.equal(frame.length, frameSize)
  assert.equal(frame[65], .5)
  assert.equal(frame[67], -.24)
})

test('model rejects malformed weights and unsupported schemas', () => {
  assert.throws(() => loadModel({ ...model, weights: [[null]] }))
  assert.throws(() => loadModel({ ...model, featureMode: 'unsupported' }))
})

test('empty and short video abstains', () => {
  assert.equal(predict(Array.from({ length: 20 }, () => frameFeatures()), model), null)
  assert.equal(predict([], model), null)
})

test('the release model includes actual finite weights and the supported vocabulary', () => {
  assert.equal(model.labels.length, 9)
  assert.ok(model.labels.includes('BACKGROUND'))
  assert.ok(model.weights.some(row => row.some(value => value !== 0)))
})

test('trained inference abstains from background and rejects malformed schema output', () => {
  const classes = model.labels.length
  const bias = Array(classes).fill(0)
  bias[model.labels.indexOf('BACKGROUND')] = 100
  const frame = frameFeatures([Array(21).fill({ x: .5, y: .5, z: 0 })], [{ label: 'Left' }])
  assert.equal(predict(Array(18).fill(frame), { ...model, bias }), null)
})

test('browser model recognizes real MediaPipe landmark observations from a test clip', () => {
  const fixture = JSON.parse(readFileSync(new URL('./isl-landmarks.json', import.meta.url)))
  assert.equal(predict(fixture.frames, model)?.label, fixture.label)
})
