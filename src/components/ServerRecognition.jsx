import { useEffect, useRef, useState } from 'react'
import { useApp } from '../context/useApp'
import { cameraRecorder, formatBackendLabel, maxUpload, requestRecognition } from '../sign/backend'
import { languages } from '../sign/catalog'
import { speak } from '../sign/media'

export default function ServerRecognition() {
  const { language, addToTimeline } = useApp()
  const preview = useRef(null)
  const media = useRef(null)
  const recorder = useRef(null)
  const request = useRef(null)
  const consentRef = useRef(false)
  const generation = useRef(0)
  const [available, setAvailable] = useState(false)
  const [consent, setConsent] = useState(false)
  const [camera, setCamera] = useState(false)
  const [busy, setBusy] = useState(false)
  const [capturing, setCapturing] = useState(false)
  const [automatic, setAutomatic] = useState(false)
  const [prediction, setPrediction] = useState(null)
  const [confirmed, setConfirmed] = useState(false)
  const [status, setStatus] = useState('Checking the optional recognition service…')
  const [speechError, setSpeechError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/recognition/status', { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error('Service unavailable')
        return response.json()
      })
      .then(payload => {
        setAvailable(payload.available === true)
        setStatus(payload.available ? 'Server recognition is off.' : 'The server checkpoint is unavailable.')
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus('The optional recognition service is unavailable.')
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    function onHide() {
      if (document.visibilityState !== 'hidden') return
      release()
      setCamera(false)
      setBusy(false)
      setCapturing(false)
      setAutomatic(false)
      setStatus('Recording and video requests stopped when this tab was hidden.')
    }
    function release() {
      generation.current += 1
      recorder.current?.cancel()
      recorder.current = null
      request.current?.abort()
      request.current = null
      media.current?.getTracks().forEach(track => track.stop())
      media.current = null
      globalThis.speechSynthesis?.cancel()
    }
    document.addEventListener('visibilitychange', onHide)
    return () => {
      document.removeEventListener('visibilitychange', onHide)
      release()
    }
  }, [])

  async function send(clip, epoch = generation.current) {
    if (!consentRef.current || request.current || epoch !== generation.current) return
    if (clip.size < 1 || clip.size > maxUpload) {
      setAutomatic(false)
      setStatus('Choose an MP4, MOV or WebM video up to 15 MB.')
      return
    }
    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    setPrediction(null)
    setConfirmed(false)
    setSpeechError('')
    setStatus('Analyzing this video on the SignConnect server…')
    const timeout = setTimeout(() => controller.abort(new Error('Recognition request timed out.')), 26000)
    try {
      const suggestion = await requestRecognition(clip, controller.signal)
      if (request.current !== controller) return
      setPrediction(suggestion)
      setStatus(suggestion ? 'Review the suggested sign.' : 'No confident match. Try one isolated sign.')
    } catch (error) {
      if (request.current === controller) {
        setAutomatic(false)
        setStatus(error.message || 'The clip could not be analyzed.')
      }
    } finally {
      clearTimeout(timeout)
      if (request.current === controller) {
        request.current = null
        setBusy(false)
      }
    }
  }

  useEffect(() => {
    if (!automatic || !consent || !camera || busy || capturing || prediction) return
    const timeout = setTimeout(() => capture(), 300)
    return () => clearTimeout(timeout)
  })

  function stop(message = 'Server recognition is off.') {
    generation.current += 1
    request.current?.abort()
    request.current = null
    recorder.current?.cancel()
    recorder.current = null
    media.current?.getTracks().forEach(track => track.stop())
    media.current = null
    if (preview.current) preview.current.srcObject = null
    globalThis.speechSynthesis?.cancel()
    setAutomatic(false)
    setCamera(false)
    setCapturing(false)
    setBusy(false)
    setPrediction(null)
    setStatus(message)
  }

  async function open() {
    if (!consentRef.current) return
    if (!globalThis.MediaRecorder || !navigator.mediaDevices?.getUserMedia || !globalThis.isSecureContext) {
      setStatus('Camera recording requires HTTPS or localhost and a supported browser.')
      return
    }
    const epoch = ++generation.current
    setBusy(true)
    setStatus('Starting the camera…')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false, video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
      })
      if (epoch !== generation.current) {
        stream.getTracks().forEach(track => track.stop())
        return
      }
      media.current = stream
      stream.getVideoTracks().forEach(track => track.addEventListener('ended', () => {
        if (epoch === generation.current) stop('The camera disconnected.')
      }))
      preview.current.srcObject = stream
      await preview.current.play()
      if (epoch === generation.current) {
        setCamera(true)
        setPrediction(null)
        setStatus('Camera ready. Capture one isolated sign.')
      }
    } catch {
      if (epoch === generation.current) stop('Camera access failed. Check browser permission.')
    } finally {
      if (epoch === generation.current) setBusy(false)
    }
  }

  function capture() {
    if (!media.current || !consentRef.current || request.current || recorder.current) return
    const epoch = generation.current
    try {
      recorder.current = cameraRecorder(media.current, clip => {
        recorder.current = null
        setCapturing(false)
        send(clip, epoch)
      }, () => stop('Camera recording failed.'))
      setCapturing(true)
      setPrediction(null)
      setStatus('Perform one sign now. Video capture lasts up to 2.8 seconds.')
    } catch {
      stop('This browser could not start video recording.')
    }
  }

  const result = prediction ? formatBackendLabel(prediction.className, language) : null
  return (
    <div>
      <h2>Server sign to text & speech</h2>
      <p className="muted">OpenHands can propose labels from 263 isolated-sign classes. Tests found frequent confident mistakes. Confirm every suggestion before sharing it.</p>
      <label className="check">
        <input type="checkbox" checked={consent} disabled={!available} onChange={event => {
          consentRef.current = event.target.checked
          setConsent(consentRef.current)
          if (!consentRef.current) stop()
          else setStatus('Choose live camera capture or a short video.')
        }} />
        Allow the SignConnect server to process the video I capture or select. No audio is recorded by the camera.
      </label>
      <div className="preview">
        <video ref={preview} aria-label="Server recognition camera preview" muted playsInline hidden={!camera} />
        {!camera && <span>Camera off</span>}
      </div>
      <div className="actions">
        <button type="button" disabled={!consent || (busy && !camera)} onClick={() => camera ? stop() : open()}>
          {camera ? 'Stop camera' : 'Start camera'}
        </button>
        <button type="button" disabled={!camera || busy} onClick={() => capturing ? recorder.current?.finish() : capture()}>
          {capturing ? 'Finish capture' : 'Capture sign'}
        </button>
      </div>
      <label className="check">
        <input type="checkbox" disabled={!camera} checked={automatic} onChange={event => {
          setAutomatic(event.target.checked)
          if (!event.target.checked && recorder.current) {
            recorder.current.cancel()
            recorder.current = null
            setCapturing(false)
            setStatus('Automatic capture stopped.')
          }
        }} />
        Send consecutive short camera clips until a suggestion is ready
      </label>
      <details className="vocabulary">
        <summary>Send a saved video to the server</summary>
        <label className="stack">
          Choose one sign, 0.5 to 8 seconds, up to 15 MB
          <input type="file" accept="video/*" disabled={!consent || camera || busy} onChange={event => {
            const clip = event.target.files[0]
            event.target.value = ''
            if (clip) send(clip)
          }} />
        </label>
        {busy && <button type="button" className="secondary" onClick={() => stop('Video analysis stopped.')}>Cancel video analysis</button>}
      </details>
      <p role="status">{status}</p>
      {result && (
        <div className="result">
          <strong lang={result.locale}>{result.text}</strong>
          {result.locale !== language && <p className="muted">English label</p>}
          <div className="actions">
            <button type="button" disabled={confirmed} onClick={() => {
              addToTimeline(result.text, 'Sign', result.locale)
              setConfirmed(true)
            }}>{confirmed ? 'Added' : 'Add to conversation'}</button>
            <button type="button" lang={language} className="secondary" onClick={() => {
              setSpeechError('')
              speak(result.text, result.locale, setSpeechError)
            }}>{languages[language].speak}</button>
            <button type="button" className="secondary" onClick={() => {
              setPrediction(null)
              setSpeechError('')
              setStatus(camera ? 'Camera ready.' : 'Choose another video.')
            }}>Dismiss suggestion</button>
          </div>
        </div>
      )}
      {speechError && <p role="alert">{speechError}</p>}
    </div>
  )
}
