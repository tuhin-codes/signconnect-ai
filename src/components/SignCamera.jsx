import { useEffect, useRef, useState } from 'react'
import { useApp } from '../context/useApp'
import { labelFor, languages } from '../sign/catalog'
import { frameFeatures, loadModel, predict } from '../sign/inference'
import { createHands, loadHands, speak, trackRecording } from '../sign/media'
import { liveRecognizer } from '../sign/live'

const samplingInterval = 1000 / 12

function cameraError(error) {
  switch (error.name) {
    case 'NotAllowedError': return 'Camera permission was denied.'
    case 'NotFoundError': return 'No camera was found.'
    case 'NotReadableError': return 'The camera is busy or unavailable.'
    default: return 'Camera or hand tracking failed to start. Try restarting the camera.'
  }
}

export default function SignCamera() {
  const { language, addToTimeline } = useApp()
  const video = useRef(null)
  const replay = useRef(null)
  const [processingClip, setProcessingClip] = useState(false)
  const recording = useRef(null)
  const autoMode = useRef(false)
  const reviewPending = useRef(false)
  const [live, setLive] = useState(false)
  const [model, setModel] = useState(null)
  const [enabled, setEnabled] = useState(false)
  const [ready, setReady] = useState(false)
  const [capturing, setCapturing] = useState(false)
  const [result, setResult] = useState(null)
  const [status, setStatus] = useState('Loading recognition model…')
  const [speechError, setSpeechError] = useState('')
  const [confirmed, setConfirmed] = useState(false)

  useEffect(() => () => {
    const active = replay.current
    replay.current = null
    active?.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    fetch(`${import.meta.env.BASE_URL}models/isl.json`, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error('Missing recognition model')
        return response.json()
      })
      .then(value => {
        setModel(loadModel(value))
        setStatus('Camera is off.')
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus('The recognition model is unavailable.')
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!enabled || !model) return
    const preview = video.current
    let disposed = false
    let tracker
    let stream
    let pending
    let frameId
    let lastSample = 0
    let lastVideoTime = -1
    let detect = liveRecognizer(model)

    function stopOnHide() {
      if (document.visibilityState === 'hidden') {
        setEnabled(false)
        setCapturing(false)
        setReady(false)
        setStatus('Camera stopped when this tab was hidden.')
      }
    }
    document.addEventListener('visibilitychange', stopOnHide)

    async function run(now) {
      if (disposed) return
      const shouldTrack = recording.current || (autoMode.current && !reviewPending.current)
      if (shouldTrack && preview.readyState >= 2 && now - lastSample >= samplingInterval && preview.currentTime !== lastVideoTime) {
        lastVideoTime = preview.currentTime
        lastSample = now
        try {
          pending = tracker.send({ image: preview })
          await pending
        } catch {
          if (!disposed) {
            setEnabled(false)
            setReady(false)
            setCapturing(false)
            setStatus('Hand tracking stopped. Restart the camera to try again.')
          }
          return
        }
      }
      if (disposed) return
      if (recording.current && (recording.current.finish || now >= recording.current.deadline)) finishCapture()
      frameId = requestAnimationFrame(run)
    }

    async function open() {
      try {
        const Hands = await loadHands()
        if (disposed) return
        stream = await navigator.mediaDevices.getUserMedia({
          audio: false,
          video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
        })
        if (disposed) {
          stream.getTracks().forEach(track => track.stop())
          return
        }
        stream.getVideoTracks().forEach(track => track.addEventListener('ended', () => {
          if (!disposed) {
            setEnabled(false)
            setReady(false)
            setCapturing(false)
            setStatus('The camera disconnected.')
          }
        }))
        preview.srcObject = stream
        await preview.play()
        if (disposed) return
        tracker = createHands(Hands)
        tracker.onResults(data => {
          if (disposed) return
          if (!recording.current && (!autoMode.current || reviewPending.current)) return
          const frame = frameFeatures(data.multiHandLandmarks, data.multiHandedness,
            preview.videoWidth / preview.videoHeight)
          if (recording.current) {
            recording.current.frames.push(frame)
          } else {
            const suggestion = detect(performance.now(), frame)
            if (suggestion) showSuggestion(suggestion)
          }
        })
        // Warm the runtime and surface initialization errors before enabling capture.
        pending = tracker.send({ image: preview })
        await pending
        if (disposed) return
        setReady(true)
        setStatus('Camera ready. Start a capture, then sign one word.')
        frameId = requestAnimationFrame(run)
      } catch (error) {
        if (disposed) return
        setEnabled(false)
        setStatus(cameraError(error))
      }
    }

    function finishCapture() {
      const prediction = predict(recording.current.frames, model)
      recording.current = null
      setCapturing(false)
      detect = liveRecognizer(model)
      showSuggestion(prediction)
    }

    function showSuggestion(prediction) {
      reviewPending.current = Boolean(prediction)
      setResult(prediction)
      setConfirmed(false)
      setSpeechError('')
      setStatus(prediction ? 'Review the suggested sign.' : 'No confident match. Try one supported sign.')
    }

    open()
    return () => {
      disposed = true
      document.removeEventListener('visibilitychange', stopOnHide)
      recording.current = null
      cancelAnimationFrame(frameId)
      stream?.getTracks().forEach(track => track.stop())
      preview.srcObject = null
      Promise.resolve(pending).catch(() => {}).then(() => tracker?.close()).catch(() => {})
      globalThis.speechSynthesis?.cancel()
    }
  }, [enabled, model])

  function toggleCamera() {
    if (enabled) {
      setEnabled(false)
      setReady(false)
      setCapturing(false)
      setStatus('Camera is off.')
    } else if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      setStatus('Camera access requires HTTPS or localhost and a supported browser.')
    } else {
      reviewPending.current = false
      setResult(null)
      setEnabled(true)
      setStatus('Starting camera and hand tracker…')
    }
  }

  async function recognizeClip(event) {
    const file = event.target.files[0]
    event.target.value = ''
    if (!file || !model || replay.current || enabled) return
    if (file.size > 30 * 1024 * 1024) {
      setStatus('Choose a video no larger than 30 MB.')
      return
    }
    const controller = new AbortController()
    replay.current = controller
    setProcessingClip(true)
    setResult(null)
    setConfirmed(false)
    setStatus('Reading the local clip…')
    try {
      const frames = await trackRecording(file, controller.signal, frameFeatures)
      if (controller.signal.aborted) return
      const prediction = predict(frames, model)
      setResult(prediction)
      setStatus(prediction ? 'Review the suggested sign.' : 'No confident match. Try one supported sign.')
    } catch (error) {
      if (!controller.signal.aborted) setStatus(error.message || 'The clip could not be processed.')
    } finally {
      if (replay.current === controller) {
        replay.current = null
        setProcessingClip(false)
        if (controller.signal.aborted) setStatus('Clip analysis stopped.')
      }
    }
  }

  function cancelClip() {
    replay.current?.abort()
    // Keep media controls locked until the frame tracker has closed.
    setStatus('Stopping clip analysis…')
  }

  const resultText = result && labelFor(result.label, language)
  return (
    <div>
      <h2>Sign to text & speech</h2>
      <p className="muted">Keep your hands and upper body visible. Sign one word per capture and check the suggestion before sharing it.</p>
      <div className="preview">
        <video ref={video} aria-label="Live camera preview" muted playsInline hidden={!enabled} />
        {!enabled && <span>Camera off</span>}
      </div>
      <div className="actions">
        <button type="button" disabled={!model || processingClip} onClick={toggleCamera}>{enabled ? 'Stop camera' : 'Start camera'}</button>
        <button type="button" disabled={!ready} onClick={() => {
          if (recording.current) {
            recording.current.finish = true
            return
          }
          recording.current = { frames: [], deadline: performance.now() + 3200, finish: false }
          setCapturing(true)
          setConfirmed(false)
          setSpeechError('')
          setResult(null)
          setStatus('Capturing for up to 3.2 seconds. Perform one sign now.')
        }}>{capturing ? 'Finish capture' : 'Capture sign'}</button>
      </div>
      <label className="check">
        <input type="checkbox" checked={live} onChange={event => {
          autoMode.current = event.target.checked
          setLive(event.target.checked)
        }} />
        Offer live suggestions while the camera is on
      </label>
      <details className="vocabulary">
        <summary>Recognize a local video clip</summary>
        <label className="stack">
          Choose a clip of one sign, up to 8 seconds and 30 MB
          <input type="file" accept="video/*" disabled={enabled || !model || processingClip} onChange={recognizeClip} />
        </label>
        {processingClip && <button type="button" className="secondary" onClick={cancelClip}>Cancel clip analysis</button>}
      </details>
      <p role="status">{status}</p>
      {result && (
        <div className="result">
          <strong lang={language}>{resultText}</strong>
          <div className="actions">
            <button type="button" disabled={confirmed} onClick={() => {
              addToTimeline(resultText, 'Sign', language)
              setConfirmed(true)
            }}>{confirmed ? 'Added' : 'Add to conversation'}</button>
            <button type="button" lang={language} className="secondary" onClick={() => {
              setSpeechError('')
              speak(resultText, language, setSpeechError)
            }}>{languages[language].speak}</button>
            <button type="button" className="secondary" onClick={() => {
              reviewPending.current = false
              setResult(null)
              setSpeechError('')
              setStatus(ready ? 'Camera ready.' : 'Camera is off.')
            }}>Dismiss suggestion</button>
          </div>
        </div>
      )}
      {speechError && <p role="alert">{speechError}</p>}
      {model && <p className="muted" lang={language}>Vocabulary: {model.labels.filter(label => label !== 'BACKGROUND')
        .map(label => labelFor(label, language)).join(' · ')}</p>}
    </div>
  )
}
