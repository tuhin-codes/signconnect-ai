import { makeFeatures } from './temporal.js'

export const researchLabels = ['BACKGROUND', 'HELLO', 'NIGHT', 'SORRY', 'STOP', 'STUDY', 'THANKS', 'TODAY', 'WELCOME']
export const crossDatasetLabels = ['BACKGROUND', 'HELLO', 'NIGHT', 'THANKS', 'TODAY']
const steps = 10
const channels = 68
const hidden = 24

function vector(value, length) {
  return Array.isArray(value) && value.length === length && value.every(Number.isFinite)
}

function matrix(value, rows, columns) {
  return Array.isArray(value) && value.length === rows && value.every(row => vector(row, columns))
}

function validPolicy(policy) {
  return policy && Number.isFinite(policy.temperature) && policy.temperature > 0 &&
    [policy.score, policy.margin].every(value => Number.isFinite(value) && value >= 0 && value <= 1) &&
    (policy.distance === null || (Number.isFinite(policy.distance) && policy.distance > 0)) &&
    (policy.energy === null || Number.isFinite(policy.energy))
}

export function validateResearchModel(model) {
  const { kind, representation, mean, scale, support_scale: supportScale, centers, spread, parameters, state } = model
  const next = model.version === 26
  const labels = next ? crossDatasetLabels : researchLabels
  const positive = row => row.every(number => number > 0)
  const validLegacy = () => matrix(centers, 9, 204) && matrix(spread, 9, 204) && spread.every(positive) &&
    vector(parameters, 4) && parameters[0] > 0 && parameters[1] > 0 && parameters[1] <= 1 &&
    parameters[2] >= 0 && parameters[2] <= 1 && parameters[3] > 0
  const validNext = () => Array.isArray(model.labels) && model.labels.join('|') === labels.join('|') &&
    Number.isFinite(model.anchor) && model.anchor >= 0 && model.anchor <= 1 && validPolicy(model.policy) &&
    Array.isArray(model.profiles) && model.profiles.length >= 4 &&
    model.profiles.every(profile => Number.isInteger(profile.label) && profile.label > 0 && profile.label < labels.length &&
      vector(profile.center, 204) && vector(profile.spread, 204) && positive(profile.spread)) &&
    labels.slice(1).every((_, index) => model.profiles.some(profile => profile.label === index + 1))

  if (kind !== 'bilstm-attention' || representation !== 'sequence' || !vector(mean, channels) ||
      !vector(scale, channels) || !positive(scale) || !vector(supportScale, 204) || !positive(supportScale) ||
      !(next ? validNext() : validLegacy()) || !state ||
      !matrix(state.position?.[0], steps, 40) || !matrix(state['embed.weight'], 40, channels) ||
      !vector(state['embed.bias'], 40) || !matrix(state['attention.weight'], 1, hidden * 2) ||
      !vector(state['attention.bias'], 1) || !matrix(state['head.1.weight'], labels.length, hidden * 4) ||
      !vector(state['head.1.bias'], labels.length)) {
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

function researchLogits(features, model) {
  const { state, mean, scale } = model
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
  return affine(state['head.1.weight'], state['head.1.bias'], [...weighted, ...maximum])
}

export function researchScores(features, model) {
  const temperature = model.policy?.temperature ?? model.parameters[0]
  return normalizedExp(researchLogits(features, model).map(value => value / temperature))
}

function withinSupport(profiles, label, pooled, scale, radius) {
  return profiles.some(profile => {
    if (profile.label !== label) return false
    const distance = Math.sqrt(pooled.reduce((sum, value, index) =>
      sum + ((value / scale[index] - profile.center[index]) / profile.spread[index]) ** 2, 0) / pooled.length)
    return distance <= radius
  })
}

function predict(samples, model, review) {
  const features = makeFeatures(samples, 'temporal', model.anchor ?? .35)
  if (!features) return null
  const [, legacyScore, legacyMargin, legacyRadius] = model.parameters ?? []
  const policy = model.policy ?? {
    temperature: model.parameters[0], score: legacyScore, margin: legacyMargin,
    distance: legacyRadius < 1e6 ? legacyRadius : null, energy: null,
  }
  const logits = researchLogits(features, model).map(value => value / policy.temperature)
  const ranking = normalizedExp(logits).map((score, index) => ({ score, index })).sort((a, b) => b.score - a.score)
  const [first, second] = ranking
  const labels = model.labels ?? researchLabels
  const alternatives = review && first.index
    ? ranking.filter(item => item.index !== 0 && item.score >= .08).slice(0, 3)
      .map(item => ({ label: labels[item.index], score: item.score }))
    : []
  const unknown = review ? { label: null, alternatives } : null
  if (!first.index || first.score < policy.score || first.score - second.score < policy.margin) return unknown
  if (policy.energy !== null) {
    const known = logits.slice(1)
    const max = Math.max(...known)
    const energy = (max + Math.log(known.reduce((sum, value) => sum + Math.exp(value - max), 0))) * policy.temperature
    if (energy < policy.energy) return unknown
  }
  if (policy.distance !== null) {
    const profiles = model.profiles ?? [{
      label: first.index, center: model.centers[first.index], spread: model.spread[first.index],
    }]
    if (!withinSupport(profiles, first.index, features.slice(-204), model.support_scale, policy.distance)) return unknown
  }
  return { label: labels[first.index], score: first.score, ...(review ? { alternatives } : {}) }
}

export function classifyResearch(samples, model, { review = false } = {}) {
  const start = performance.now()
  const result = predict(samples, model, review)
  performance.measure('SignConnect classifier', { start, end: performance.now() })
  performance.clearMeasures('SignConnect classifier')
  return result
}
