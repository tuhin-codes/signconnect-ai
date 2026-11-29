import { useEffect, useRef, useState } from 'react'
import { useApp } from '../context/useApp'
import SignPlayback from './SignPlayback'

export default function VoiceToSign() {
  const { language } = useApp()
  const microphone = useRef(null)
  const [text, setText] = useState('')
  const [consent, setConsent] = useState(false)
  const [recording, setRecording] = useState(false)
  const [status, setStatus] = useState('')
  const Speech = globalThis.SpeechRecognition ?? globalThis.webkitSpeechRecognition

  useEffect(() => () => {
    const active = microphone.current
    microphone.current = null
    active?.abort()
  }, [])

  function start() {
    if (!Speech || microphone.current || !consent) return
    try {
      const recognition = new Speech()
      microphone.current = recognition
      recognition.lang = language
      recognition.continuous = false
      recognition.interimResults = false
      recognition.onstart = () => {
        if (microphone.current === recognition) setStatus('Listening…')
      }
      recognition.onresult = event => {
        if (microphone.current !== recognition) return
        setText(event.results[event.resultIndex][0].transcript.slice(0, 300))
        setStatus('Review the transcript, then play the signs.')
      }
      recognition.onerror = event => {
        if (microphone.current !== recognition) return
        const messages = {
          'not-allowed': 'Microphone access was denied.',
          'audio-capture': 'No microphone is available.',
          'no-speech': 'No speech was detected.',
          'language-not-supported': 'This browser does not support speech recognition in the selected language.',
          network: 'The browser speech service is unreachable.',
        }
        setStatus(messages[event.error] ?? 'Speech recognition ended before a transcript was available.')
      }
      recognition.onend = () => {
        if (microphone.current !== recognition) return
        microphone.current = null
        setRecording(false)
        setStatus(previous => previous === 'Listening…' || previous === 'Opening microphone…' ? 'Microphone stopped.' : previous)
      }
      recognition.start()
      setRecording(true)
      setStatus('Opening microphone…')
    } catch {
      microphone.current = null
      setRecording(false)
      setStatus('The microphone could not start. You can type below.')
    }
  }

  function cancel() {
    const active = microphone.current
    microphone.current = null
    active?.abort()
    setRecording(false)
    setStatus('Microphone stopped.')
  }

  return (
    <>
      <h2>Voice to sign</h2>
      <SignPlayback source="Voice / edited text" text={text} setText={setText}>
        {Speech && globalThis.isSecureContext ? (
          <>
            <label className="check">
              <input type="checkbox" checked={consent} onChange={event => {
                setConsent(event.target.checked)
                if (!event.target.checked && microphone.current) cancel()
              }} />
              Allow the browser speech service to process microphone audio. Your browser may send audio to its provider.
            </label>
            <div className="actions">
              <button type="button" disabled={!consent || recording} onClick={start}>Start microphone</button>
              <button type="button" className="secondary" onClick={cancel} disabled={!recording}>Stop microphone</button>
            </div>
          </>
        ) : <p>Speech input is unavailable in this browser or on this connection. Type your message below.</p>}
        <p role="status">{status}</p>
      </SignPlayback>
    </>
  )
}
