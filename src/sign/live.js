import { hasHand } from './temporal.js'
import { classifyResearch } from './research.js'

const minimumDuration = 450
const pauseDuration = 250
const maximumDuration = 2500
const evidenceInterval = 300

export function liveRecognizer(model) {
  let samples = []
  let first = 0
  let lastHand = 0
  let lastCheck = 0
  let lastLabel = null

  function reset() {
    samples = []
    lastLabel = null
    first = 0
    lastHand = 0
    lastCheck = 0
  }

  function observe(sample) {
    const { time } = sample
    if (!samples.length) {
      if (!hasHand(sample)) return null
      first = time
      lastCheck = time
    }
    if (hasHand(sample)) lastHand = time
    samples.push(sample)
    const elapsed = time - first
    const ended = time - lastHand >= pauseDuration || elapsed >= maximumDuration
    if (elapsed < minimumDuration || (!ended && time - lastCheck < evidenceInterval)) {
      if (ended) reset()
      return null
    }
    const result = classifyResearch(samples, model, { review: true })
    const repeat = result?.label && result.label === lastLabel
    lastCheck = time
    lastLabel = result?.label
    if (ended || repeat) {
      reset()
      return !result?.label || (model.version === 26 && !repeat) ? null : result
    }
    return null
  }

  return { observe, reset }
}
