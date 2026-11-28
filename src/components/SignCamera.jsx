import { useEffect, useRef, useState } from 'react'
import { useApp } from '../context/useApp'
import { labelFor, languages } from '../sign/catalog'
import { sampleInterval } from '../sign/temporal'
import { classifyResearch, researchLabels, validateResearchModel } from '../sign/research'
import { speak, trackRecording } from '../sign/media'
import { createTracker } from '../sign/tracker'
import { liveRecognizer } from '../sign/live'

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
  const [experiment, setExperiment] = useState(false)
  const [profile, setProfile] = useState('cross-dataset')
  const [model, setModel] = useState(null)
  const [enabled, setEnabled] = useState(false)
  const [ready, setReady] = useState(false)
  const [capturing, setCapturing] = useState(false)
  const [result, setResult] = useState(null)
  const [status, setStatus] = useState('The recognition experiment is off.')
  const [speechError, setSpeechError] = useState('')
  const [confirmed, setConfirmed] = useState(false)

  useEffect(() => () => {
    const active = replay.current
    replay.current = null
    active?.abort()
  }, [])

  useEffect(() => {
    if (!experiment) return
    const controller = new AbortController()
    const asset = profile === 'legacy' ? 'isl-v25-research.json' : 'isl-v26-research.json'
    fetch(`${import.meta.env.BASE_URL}models/${asset}`, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error('Missing recognition model')
        return response.json()
      })
      .then(value => {
        setModel(validateResearchModel(value))
        setStatus('Camera is off.')
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus('The recognition model is unavailable.')
      })
    return () => controller.abort()
  }, [experiment, profile])

  useEffect(() => {
    if (!enabled || !model) return
    const preview = video.current
    let disposed = false
    let tracker
    let stream
    let frameId
    let lastSample = -Infinity
    let wasLive = false
    const detect = liveRecognizer(model)

    function stopOnHide() {
      if (document.visibilityState === 'hidden') {
        setEnabled(false)
        setCapturing(false)
        setReady(false)
        setStatus('Camera stopped when this tab was hidden.')
      }
    }
    document.addEventListener('visibilitychange', stopOnHide)

    const videoCallbacks = typeof preview.requestVideoFrameCallback === 'function'
    function schedule() {
      frameId = videoCallbacks
        ? preview.requestVideoFrameCallback((now, metadata) => run(now, metadata.mediaTime * 1000))
        : requestAnimationFrame(now => run(now, preview.currentTime * 1000))
    }

    function run(now, mediaTime) {
      if (disposed) return
      const live = autoMode.current && !reviewPending.current
      if (live !== wasLive) {
        detect.reset()
        wasLive = live
      }
      try {
        if ((recording.current || live) && preview.readyState >= 2 && mediaTime - lastSample >= sampleInterval - 3) {
          const sample = tracker.observe(preview, Math.round(mediaTime))
          lastSample = mediaTime
          if (recording.current) recording.current.frames.push(sample)
          else if (live) {
            const suggestion = detect.observe(sample)
            if (suggestion) showSuggestion(suggestion)
          }
        }
        if (recording.current && (recording.current.finish || now >= recording.current.deadline)) finishCapture()
        schedule()
      } catch {
        setEnabled(false)
        setReady(false)
        setCapturing(false)
        setStatus('Hand tracking stopped. Restart the camera to try again.')
      }
    }

    async function open() {
      try {
        const openedTracker = await createTracker()
        if (disposed) {
          openedTracker.close()
          return
        }
        tracker = openedTracker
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
        setReady(true)
        setStatus('Camera ready. Start a capture, then sign one word.')
        schedule()
      } catch (error) {
        if (disposed) return
        setEnabled(false)
        setStatus(cameraError(error))
      }
    }

    function finishCapture() {
      const prediction = classifyResearch(recording.current.frames, model)
      recording.current = null
      setCapturing(false)
      detect.reset()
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
      if (videoCallbacks) preview.cancelVideoFrameCallback(frameId)
      else cancelAnimationFrame(frameId)
      stream?.getTracks().forEach(track => track.stop())
      preview.srcObject = null
      tracker?.close()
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
      const frames = await trackRecording(file, controller.signal)
      if (controller.signal.aborted) return
      const prediction = classifyResearch(frames, model)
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
      <p className="muted">Recognition experiments can miss signs or suggest the wrong word.</p>
      <div className="actions">
        <label htmlFor="recognition-model">Recognition model</label>
        <select id="recognition-model" value={profile} disabled={experiment} onChange={event => setProfile(event.target.value)}>
          <option value="cross-dataset">V2.6 cross-dataset, four signs</option>
          <option value="legacy">V2.5 legacy, eight signs</option>
        </select>
        <button type="button" aria-pressed={experiment} onClick={() => {
          if (experiment) {
            replay.current?.abort()
            replay.current = null
            setProcessingClip(false)
            autoMode.current = false
            setLive(false)
            setEnabled(false)
            setReady(false)
            setCapturing(false)
            setModel(null)
            setResult(null)
            setSpeechError('')
            setStatus('The recognition experiment is off.')
          } else {
            setStatus('Loading recognition model…')
          }
          setExperiment(!experiment)
        }}>{experiment ? 'Disable recognition experiment' : 'Enable recognition experiment'}</button>
      </div>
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
        <input type="checkbox" disabled={!model} checked={live} onChange={event => {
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
      {model && <p className="muted" lang={language}>Vocabulary: {(model.labels ?? researchLabels).filter(label => label !== 'BACKGROUND')
        .map(label => labelFor(label, language)).join(' · ')}</p>}
    </div>
  )
}
