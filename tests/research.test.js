import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { makeFeatures } from '../src/sign/temporal.js'
import { classifyResearch, researchScores, validateResearchModel } from '../src/sign/research.js'

const read = file => JSON.parse(readFileSync(new URL(file, import.meta.url)))
const model = validateResearchModel(read('../public/models/isl-v25-research.json'))
const { samples } = read('./temporal-parity.json')

test('browser BiLSTM softmax agrees with PyTorch on real training clip landmarks', () => {
  const expected = read('./research-scores.json')
  const actual = researchScores(makeFeatures(samples, 'temporal', .35), model)
  actual.forEach((value, index) => assert.ok(Math.abs(expected[index] - value) < 2e-6, `class ${index}`))
})

test('research model rejects malformed parameters and empty capture evidence', () => {
  assert.throws(() => validateResearchModel({ ...model, parameters: [1, 0, 0, 1] }))
  assert.equal(classifyResearch([], model), null)
  assert.equal(classifyResearch(samples.map(({ time }) => ({ time, frame: Array(128).fill(0) })), model), null)
})
