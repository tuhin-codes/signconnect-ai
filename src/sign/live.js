import { predict } from './inference'

export function liveRecognizer(model) {
  let samples = []
  let previous = null
  let nextCheck = 0
  return (time, frame) => {
    samples.push({ time, frame })
    samples = samples.filter(sample => time - sample.time <= 2700)
    if (time < nextCheck || time - samples[0].time < 1700) return null
    nextCheck = time + 320
    const result = predict(samples.map(sample => sample.frame), model)
    const repeated = result && result.label === previous
    previous = result?.label
    if (!repeated) return null
    samples = []
    previous = null
    return result
  }
}
