import { makeFeatures } from './temporal.js'

export const researchLabels = ['BACKGROUND', 'HELLO', 'NIGHT', 'SORRY', 'STOP', 'STUDY', 'THANKS', 'TODAY', 'WELCOME']
const steps = 10
const channels = 68
const hidden = 24

function vector(value, length) {
  return Array.isArray(value) && value.length === length && value.every(Number.isFinite)
}

function matrix(value, rows, columns) {
  return Array.isArray(value) && value.length === rows && value.every(row => vector(row, columns))
}

export function validateResearchModel(model) {
  const { kind, representation, mean, scale, support_scale: supportScale, centers, spread, parameters, state } = model
  if (kind !== 'bilstm-attention' || representation !== 'sequence' || !vector(mean, channels) ||
      !vector(scale, channels) || scale.some(number => number <= 0) ||
      !vector(supportScale, 204) || supportScale.some(number => number <= 0) ||
      !matrix(centers, 9, 204) || !matrix(spread, 9, 204) || spread.some(row => row.some(number => number <= 0)) ||
      !vector(parameters, 4) || parameters[0] <= 0 || parameters[1] <= 0 || parameters[1] > 1 ||
      parameters[2] < 0 || parameters[2] > 1 || parameters[3] <= 0 || !state ||
      !matrix(state.position?.[0], steps, 40) || !matrix(state['embed.weight'], 40, channels) ||
      !vector(state['embed.bias'], 40) || !matrix(state['attention.weight'], 1, hidden * 2) ||
      !vector(state['attention.bias'], 1) || !matrix(state['head.1.weight'], 9, hidden * 4) ||
      !vector(state['head.1.bias'], 9)) {
    throw new Error('Unsupported research model')
  }
  for (const suffix of ['', '_reverse']) {
    if (!matrix(state[`encoder.weight_ih_l0${suffix}`], hidden * 4, 40) ||
        !matrix(state[`encoder.weight_hh_l0${suffix}`], hidden * 4, hidden) ||
        !vector(state[`encoder.bias_ih_l0${suffix}`], hidden * 4) ||
        !vector(state[`encoder.bias_hh_l0${suffix}`], hidden * 4)) {
      throw new Error('Invalid recurrent model weights')
    }
  }
  return model
}

function affine(weights, bias, values) {
  return weights.map((row, index) => {
    let sum = bias[index]
    for (let feature = 0; feature < row.length; feature += 1) sum += row[feature] * values[feature]
    return sum
  })
}

function normalizedExp(logits) {
  const max = Math.max(...logits)
  const values = logits.map(value => Math.exp(value - max))
  const sum = values.reduce((total, value) => total + value, 0)
  return values.map(value => value / sum)
}

const sigmoid = value => 1 / (1 + Math.exp(-value))

function recurrent(inputs, state, reverse) {
  const suffix = reverse ? '_reverse' : ''
  const inputWeights = state[`encoder.weight_ih_l0${suffix}`]
  const memoryWeights = state[`encoder.weight_hh_l0${suffix}`]
  const inputBias = state[`encoder.bias_ih_l0${suffix}`]
  const memoryBias = state[`encoder.bias_hh_l0${suffix}`]
  const memory = new Array(hidden).fill(0)
  let output = new Array(hidden).fill(0)
  const sequence = new Array(inputs.length)
  for (let step = 0; step < inputs.length; step += 1) {
    const index = reverse ? inputs.length - 1 - step : step
    const x = affine(inputWeights, inputBias, inputs[index])
    const h = affine(memoryWeights, memoryBias, output)
    const gates = x.map((value, component) => value + h[component])
    output = memory.map((value, component) => {
      const input = sigmoid(gates[component])
      const forget = sigmoid(gates[component + hidden])
      const update = Math.tanh(gates[component + hidden * 2])
      const expose = sigmoid(gates[component + hidden * 3])
      const next = forget * value + input * update
      memory[component] = next
      return expose * Math.tanh(next)
    })
    sequence[index] = output
  }
  return sequence
}

export function researchScores(features, model) {
  const { state, mean, scale, parameters } = model
  const inputs = state.position[0].map((position, step) => {
    const row = mean.map((average, feature) => (features[step * channels + feature] - average) / scale[feature])
    return affine(state['embed.weight'], state['embed.bias'], row).map((value, index) => value + position[index])
  })
  const forward = recurrent(inputs, state, false)
  const backward = recurrent(inputs, state, true)
  const encoded = forward.map((row, index) => [...row, ...backward[index]])
  const attention = normalizedExp(encoded.map(row => affine(state['attention.weight'], state['attention.bias'], row)[0]))
  const weighted = new Array(hidden * 2).fill(0)
  const maximum = new Array(hidden * 2).fill(-Infinity)
  for (const [step, row] of encoded.entries()) {
    for (let feature = 0; feature < row.length; feature += 1) {
      weighted[feature] += attention[step] * row[feature]
      maximum[feature] = Math.max(maximum[feature], row[feature])
    }
  }
  return normalizedExp(affine(state['head.1.weight'], state['head.1.bias'], [...weighted, ...maximum])
    .map(value => value / parameters[0]))
}

function predict(samples, model) {
  const features = makeFeatures(samples, 'temporal', .35)
  if (!features) return null
  const [first, second] = researchScores(features, model).map((score, index) => ({ score, index }))
    .sort((a, b) => b.score - a.score)
  const [, threshold, margin, support] = model.parameters
  if (!first.index || first.score < threshold || first.score - second.score < margin) return null
  if (support < 1e6) {
    const center = model.centers[first.index]
    const spread = model.spread[first.index]
    const pooled = features.slice(-204)
    const distance = Math.sqrt(pooled.reduce((sum, value, index) =>
      sum + ((value / model.support_scale[index] - center[index]) / spread[index]) ** 2, 0) / pooled.length)
    if (distance > support) return null
  }
  return { label: researchLabels[first.index], score: first.score }
}

export function classifyResearch(samples, model) {
  const start = performance.now()
  const result = predict(samples, model)
  performance.measure('SignConnect classifier', { start, end: performance.now() })
  performance.clearMeasures('SignConnect classifier')
  return result
}
