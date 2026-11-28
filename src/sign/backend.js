import { catalog, labelFor } from './catalog.js'

export const maxUpload = 15 * 1024 * 1024

const aliases = {
  thankyou: 'THANKS',
}

const names = {
  streetorroad: 'Street or road', storeorshop: 'Store or shop', trainticket: 'Train ticket',
  howareyou: 'How are you', goodafternoon: 'Good afternoon',
  goodevening: 'Good evening', goodnight: 'Good night',
  biglarge: 'Big / large', smalllittle: 'Small / little', cellphone: 'Cell phone',
}

export function formatBackendLabel(raw, locale) {
  const source = raw.replace(/^(?:\d+|Ex)\.\s*/, '')
  const key = source.toLowerCase().replace(/[^a-z]/g, '')
  const sign = aliases[key] ?? Object.keys(catalog).find(id =>
    catalog[id][0].split('|').some(alias => alias.toLowerCase().replace(/[^a-z]/g, '') === key))
  if (sign && catalog[sign]) return { text: labelFor(sign, locale), locale }
  const normalized = (names[key] ?? source.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/\s*\(/g, ' (')).trim()
  const text = normalized.charAt(0).toUpperCase() + normalized.slice(1)
  return { text, locale: 'en-IN' }
}

export async function requestRecognition(clip, signal) {
  const response = await fetch('/api/recognition/predict', {
    method: 'POST', body: clip, signal, credentials: 'same-origin',
    headers: { 'X-SignConnect': 'explicit-video-consent', 'Content-Type': clip.type || 'application/octet-stream' },
  })
  const payload = await response.json()
  if (!response.ok) throw new Error(typeof payload.detail === 'string' ? payload.detail : 'Recognition is unavailable.')
  return payload.prediction
}

export function cameraRecorder(stream, onClip, onError) {
  const type = ['video/webm;codecs=vp8', 'video/webm', 'video/mp4']
    .find(value => MediaRecorder.isTypeSupported(value))
  const recorder = new MediaRecorder(stream, { ...(type ? { mimeType: type } : {}), videoBitsPerSecond: 650000 })
  const chunks = []
  let canceled = false
  const timer = setTimeout(finish, 2800)
  recorder.ondataavailable = event => { if (!canceled && event.data.size) chunks.push(event.data) }
  recorder.onerror = () => {
    clearTimeout(timer)
    if (!canceled) onError()
  }
  recorder.onstop = () => {
    clearTimeout(timer)
    if (!canceled) onClip(new Blob(chunks, { type: recorder.mimeType }))
  }
  try {
    recorder.start()
  } catch (error) {
    clearTimeout(timer)
    throw error
  }

  function finish() {
    clearTimeout(timer)
    if (recorder.state === 'recording') recorder.stop()
  }
  return { finish, cancel: () => { canceled = true; finish() } }
}
