const joints = [0, 4, 5, 8, 9, 12, 13, 16, 17, 20]
const steps = 10
const handSize = 64
export const sampleInterval = 1000 / 12

export const hasHand = ({ frame }) => Boolean(frame[0] || frame[handSize])

export function encodeHands(result, aspect) {
  const frame = new Float32Array(128)
  const order = result.landmarks.map((_, index) => index)
    .sort((a, b) => (result.handedness[b]?.[0]?.score ?? 0) - (result.handedness[a]?.[0]?.score ?? 0))
  for (const index of order) {
    const name = result.handedness[index]?.[0]?.categoryName
    const points = result.landmarks[index]
    if ((name !== 'Left' && name !== 'Right') || points.length !== 21) continue
    const offset = name === 'Left' ? 0 : handSize
    if (frame[offset]) continue
    frame[offset] = 1
    for (const [joint, { x, y, z }] of points.entries()) {
      frame[offset + 1 + joint * 3] = (x - .5) * aspect
      frame[offset + 2 + joint * 3] = y - .5
      frame[offset + 3 + joint * 3] = z * aspect
    }
  }
  return frame
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b)
  const middle = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2
}

function nearestHand(samples, offset, time) {
  let nearest
  let distance = Infinity
  for (const sample of samples) {
    const gap = Math.abs(sample.time - time)
    if (sample.frame[offset] && gap < distance) {
      nearest = sample.frame
      distance = gap
    }
  }
  return distance <= 175 ? nearest : null
}

export function makeFeatures(samples, representation, anchor) {
  if (samples.length < 5) return null
  const active = samples.filter(hasHand)
  if (active.length < 5 || active.at(-1).time - active[0].time < 250) return null
  const first = Math.max(samples[0].time, active[0].time - 80)
  const last = Math.min(samples.at(-1).time, active.at(-1).time + 80)
  const xs = []
  const ys = []
  const palms = []
  for (const { frame } of active) {
    for (const offset of [0, handSize]) {
      if (!frame[offset]) continue
      const x = frame[offset + 1]
      const y = frame[offset + 2]
      xs.push(x)
      ys.push(y)
      palms.push(Math.hypot(frame[offset + 28] - x, frame[offset + 29] - y))
    }
  }
  const centerX = median(xs)
  const centerY = median(ys)
  const scale = Math.max(median(palms), .025)
  const rows = []
  for (let step = 0; step < steps; step += 1) {
    const time = first + step * (last - first) / (steps - 1)
    const row = []
    for (const offset of [0, handSize]) {
      const frame = nearestHand(samples, offset, time)
      if (!frame) {
        row.push(...new Array(34).fill(0))
        continue
      }
      const x = frame[offset + 1]
      const y = frame[offset + 2]
      const z = frame[offset + 3]
      row.push(1, (x - centerX) / scale, (y - centerY) / scale, y * anchor)
      for (const joint of joints) {
        const index = offset + 1 + joint * 3
        row.push((frame[index] - x) / scale, (frame[index + 1] - y) / scale, (frame[index + 2] - z) / scale)
      }
    }
    rows.push(row)
  }
  const means = []
  const deviations = []
  const ranges = []
  for (let column = 0; column < rows[0].length; column += 1) {
    const values = rows.map(row => row[column])
    const mean = values.reduce((sum, value) => sum + value, 0) / steps
    means.push(mean)
    deviations.push(Math.sqrt(values.reduce((sum, value) => sum + (value - mean) ** 2, 0) / steps))
    ranges.push(Math.max(...values) - Math.min(...values))
  }
  const pooled = [...means, ...deviations, ...ranges]
  return representation === 'pooled' ? pooled : [...rows.flat(), ...pooled]
}

export function validateTemporalModel(model) {
  const { schema, architecture, representation, labels, layers, mean, scale, anchor, threshold, margin, temperature } = model
  const expected = representation === 'pooled' ? 204 : 884
  const vector = (values, length) => Array.isArray(values) && values.length === length && values.every(Number.isFinite)
  if (schema !== 'isl-temporal-v2' || !['linear', 'mlp'].includes(architecture) ||
      !['pooled', 'temporal'].includes(representation) ||
      !Array.isArray(labels) || labels.length !== 9 || new Set(labels).size !== labels.length ||
      !labels.includes('BACKGROUND') || labels.some(label => typeof label !== 'string') ||
      !vector(mean, expected) || !vector(scale, expected) || scale.some(value => value <= 0) ||
      ![anchor, threshold, margin].every(value => Number.isFinite(value) && value >= 0 && value <= 1) ||
      !Number.isFinite(temperature) || temperature <= 0 || temperature > 10 ||
      !Array.isArray(layers) || layers.length !== (architecture === 'linear' ? 1 : 2)) {
    throw new Error('Unsupported recognition model')
  }
  let input = expected
  for (const [index, layer] of layers.entries()) {
    const output = index === layers.length - 1 ? labels.length : 32
    if (!vector(layer.bias, output) || !Array.isArray(layer.weights) || layer.weights.length !== output ||
        !layer.weights.every(row => vector(row, input))) throw new Error('Invalid recognition weights')
    input = output
  }
  return model
}

function classify(samples, model) {
  const features = makeFeatures(samples, model.representation, model.anchor)
  if (!features) return null
  let inputs = features.map((value, index) => (value - model.mean[index]) / model.scale[index])
  for (const [index, layer] of model.layers.entries()) {
    inputs = layer.weights.map((row, out) => {
      let sum = layer.bias[out]
      for (let i = 0; i < row.length; i += 1) sum += row[i] * inputs[i]
      return index === model.layers.length - 1 ? sum / model.temperature : Math.max(0, sum)
    })
  }
  const max = Math.max(...inputs)
  const weights = inputs.map(value => Math.exp(value - max))
  const total = weights.reduce((sum, value) => sum + value, 0)
  const [first, second] = weights.map((weight, index) => ({ label: model.labels[index], score: weight / total }))
    .sort((a, b) => b.score - a.score)
  return first.label !== 'BACKGROUND' && first.score >= model.threshold && first.score - second.score >= model.margin
    ? first : null
}


export function classifySamples(samples, model) {
  const start = performance.now()
  const result = classify(samples, model)
  performance.measure('SignConnect classifier', { start, end: performance.now() })
  performance.clearMeasures('SignConnect classifier')
  return result
}
