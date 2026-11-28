export const frameSize = 128
const handSize = 64

// Legacy Hands labels assume a mirror, so unmirrored input reverses the reported labels.
export function frameFeatures(hands = [], handedness = [], aspect = 1) {
  const frame = new Array(frameSize).fill(0)
  for (const [index, points] of hands.entries()) {
    const label = handedness[index]?.label
    if (points.length !== 21 || !['Right', 'Left'].includes(label)) continue
    const offset = label === 'Right' ? 0 : handSize
    if (frame[offset]) continue
    frame[offset] = 1
    points.forEach(({ x, y, z }, joint) => {
      frame[offset + 1 + joint * 3] = (x - 0.5) * aspect
      frame[offset + 2 + joint * 3] = y - 0.5
      frame[offset + 3 + joint * 3] = z * aspect
    })
  }
  return frame
}

export function loadModel(model) {
  const { labels, mean, scale, weights, bias, steps, minScore, minMargin } = model
  const vector = (values, length) => Array.isArray(values) && values.length === length && values.every(Number.isFinite)
  const size = steps * frameSize
  if (model.schema !== 'hands-temporal-v1' || ![undefined, 'raw', 'centered'].includes(model.featureMode) || !Number.isInteger(steps) || steps < 4 || steps > 64 ||
      !Array.isArray(labels) || labels.length < 2 || labels.length > 300 ||
      new Set(labels).size !== labels.length || labels.some(label => typeof label !== 'string') ||
      !vector(mean, size) || !vector(scale, size) || scale.some(value => value <= 0) ||
      !vector(bias, labels.length) || !Array.isArray(weights) || weights.length !== labels.length ||
      !weights.every(row => vector(row, size)) ||
      ![minScore, minMargin].every(value => Number.isFinite(value) && value >= 0 && value <= 1)) {
    throw new Error('Unsupported recognition model')
  }
  return model
}

function median(values) {
  const sorted = values.slice().sort((a, b) => a - b)
  const middle = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2
}

function centerFrames(frames) {
  const wristsX = []
  const wristsY = []
  const palms = []
  for (const frame of frames) {
    for (const offset of [0, handSize]) {
      if (!frame[offset]) continue
      const x = frame[offset + 1]
      const y = frame[offset + 2]
      wristsX.push(x)
      wristsY.push(y)
      palms.push(Math.hypot(frame[offset + 28] - x, frame[offset + 29] - y))
    }
  }
  const x = median(wristsX)
  const y = median(wristsY)
  const scale = Math.max(median(palms), .035)
  return frames.map(frame => frame.map((value, index) => {
    const local = index % handSize
    if (local === 0 || !frame[index - local]) return value
    const axis = (local - 1) % 3
    return (value - [x, y, 0][axis]) / scale
  }))
}

function predictWindow(frames, model) {
  if (frames.length < 6 || frames.filter(frame => frame[0] || frame[handSize]).length < frames.length * 0.4) {
    return null
  }
  const { labels, mean, scale, weights, bias, steps, minScore, minMargin } = model
  const input = model.featureMode === 'centered' ? centerFrames(frames) : frames
  const logits = bias.slice()
  for (let step = 0; step < steps; step += 1) {
    const sample = input[Math.floor(step * (input.length - 1) / (steps - 1) + 0.5)]
    for (let feature = 0; feature < frameSize; feature += 1) {
      const index = step * frameSize + feature
      const value = (sample[feature] - mean[index]) / scale[index]
      for (let label = 0; label < logits.length; label += 1) logits[label] += value * weights[label][index]
    }
  }
  const max = Math.max(...logits)
  const exps = logits.map(logit => Math.exp(logit - max))
  const total = exps.reduce((sum, value) => sum + value, 0)
  const predictions = labels.map((label, index) => ({ label, score: exps[index] / total }))
    .sort((a, b) => b.score - a.score)
  const [first, second] = predictions
  return first.score >= minScore && first.score - second.score >= minMargin
    ? first : null
}


export function predict(frames, model) {
  const votes = new Map()
  const trims = new Set([0, .04, .08, .12].map(fraction => Math.round(frames.length * fraction)))
  for (const trim of trims) {
    const suggestion = predictWindow(frames.slice(trim, frames.length - trim), model)
    if (!suggestion) continue
    const previous = votes.get(suggestion.label)
    votes.set(suggestion.label, { ...suggestion, votes: (previous?.votes ?? 0) + 1 })
  }
  const [first, second] = [...votes.values()].sort((a, b) => b.votes - a.votes)
  return first && first.label !== 'BACKGROUND' && first.votes >= 2 && first.votes > (second?.votes ?? 0)
    ? { label: first.label, score: first.score }
    : null
}
