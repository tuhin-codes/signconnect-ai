function findVoice(available, locale) {
  const lower = locale.toLowerCase()
  const prefix = lower.split('-')[0]
  return available.find(voice => voice.lang.toLowerCase() === lower) ??
    available.find(voice => voice.lang.toLowerCase().split(/[-_]/)[0] === prefix)
}

export function speakMessage(entries, onError) {
  const synth = globalThis.speechSynthesis
  const available = synth?.getVoices().filter(voice => voice.localService) ?? []
  const parts = []
  for (const { text, locale } of entries) {
    const trimmed = text.trim()
    if (!trimmed) continue
    const previous = parts.at(-1)
    if (previous?.locale === locale) previous.text += ` ${trimmed}`
    else parts.push({ text: trimmed, locale })
  }
  if (!parts.length) return false
  const queue = parts.map(part => ({ text: part.text, voice: findVoice(available, part.locale) }))
  if (!globalThis.SpeechSynthesisUtterance || queue.some(item => !item.voice)) {
    onError('A local voice is missing for a language in this message. Install that voice or share the text.')
    return false
  }
  synth.cancel()
  for (const { text, voice } of queue) {
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.voice = voice
    utterance.lang = voice.lang
    utterance.onerror = ({ error }) => {
      if (error !== 'canceled' && error !== 'interrupted') onError('A selected voice could not play.')
    }
    synth.speak(utterance)
  }
  return true
}
