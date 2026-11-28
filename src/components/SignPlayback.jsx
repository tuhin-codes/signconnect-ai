import { lazy, Suspense, useRef, useState } from 'react'
import { useApp } from '../context/useApp'
import { catalog, labelFor, languages, planSigns } from '../sign/catalog'
import { recordedSigns, recordingUrl } from '../sign/recordings'
import SignLibrary from './SignLibrary'

const AvatarPlayer = import.meta.env.VITE_ENABLE_AVATAR_PREVIEW === '1'
  ? lazy(() => import('./Avatar/AvatarPlayer')) : null
const avatarSigns = new Set(Object.keys(catalog).filter(sign => catalog[sign][3]))

export default function SignPlayback({ text, setText, source, children }) {
  const { language, addToTimeline, playbackSpeed: speed, setPlaybackSpeed: setSpeed } = useApp()
  const video = useRef(null)
  const [output, setOutput] = useState('recording')
  const [job, setJob] = useState(null)
  const [index, setIndex] = useState(0)
  const [paused, setPaused] = useState(false)
  const [error, setError] = useState('')
  const [finished, setFinished] = useState(false)
  const [allowPartial, setAllowPartial] = useState(false)
  const available = output === 'recording' ? recordedSigns : avatarSigns
  const labels = languages[language]
  const blocked = Boolean(job?.unknown.length) && !allowPartial
  const sign = blocked ? null : job?.signs[index]

  function play(event) {
    event.preventDefault()
    setError('')
    setPaused(false)
    setFinished(false)
    setAllowPartial(false)
    setIndex(0)
    setJob(previous => ({ ...planSigns(text, language, available), id: (previous?.id ?? 0) + 1 }))
  }

  function advance() {
    if (index + 1 < job.signs.length) {
      setError('')
      setIndex(index + 1)
    } else {
      setFinished(true)
    }
  }

  function togglePause() {
    if (paused) {
      if (video.current) video.current.play().catch(() => setError('Playback could not resume. Press Play signs to retry.'))
    } else {
      video.current?.pause()
    }
    setPaused(!paused)
  }

  return (
    <div>
      {children}
      <form onSubmit={play}>
        <label className="stack" lang={language}>
          {labels.input}
          <textarea lang={language} rows={2} maxLength={300} placeholder={labels.sample} value={text}
            onChange={event => setText(event.target.value)} />
        </label>
        <div className="actions">
          <div className="select-row">
            <label htmlFor="sign-display">Display</label>
            <select id="sign-display" value={output} onChange={event => {
              setOutput(event.target.value)
              setJob(null)
              setError('')
            }}>
              <option value="recording">ISL video</option>
              {AvatarPlayer && <option value="avatar">3D avatar preview</option>}
            </select>
          </div>
          <div className="select-row">
            <label htmlFor="sign-speed">Speed</label>
            <select id="sign-speed" value={speed} onChange={event => {
              const next = Number(event.target.value)
              setSpeed(next)
              if (video.current) video.current.playbackRate = next
            }}>
              <option value={1}>1×</option>
              <option value={.75}>0.75×</option>
              <option value={.5}>0.5×</option>
            </select>
          </div>
        </div>
        <p className="muted">{output === 'recording' ? 'Playback shows isolated signs in input order. ISL has its own grammar.' :
          'The inherited 3D clips are animation previews. Their accuracy as Indian Sign Language is unverified.'}</p>
        <div className="actions">
          <button lang={language} type="submit" disabled={!text.trim()}>{labels.play}</button>
          <button type="button" className="secondary" disabled={!sign || finished || Boolean(error)} onClick={togglePause}>
            {paused ? 'Resume' : 'Pause'}
          </button>
          <button type="button" className="secondary" disabled={!job} onClick={() => {
            setJob(null)
            setError('')
          }}>Stop</button>
          <button type="button" className="secondary" disabled={!text.trim()} onClick={() => addToTimeline(text.trim(), source, language)}>
            Add message to conversation
          </button>
        </div>
      </form>
      <details className="vocabulary">
        <summary>Supported words</summary>
        {output === 'recording'
          ? <SignLibrary onUse={label => {
            setJob(null)
            setText(`${text.trim()} ${label}`.trim().slice(0, 300))
          }} />
          : <p lang={language}>{[...available].map(key => labelFor(key, language)).join(' · ')}</p>}
      </details>
      {output === 'recording' && (
        <details className="vocabulary" onToggle={event => {
          if (!event.currentTarget.open) event.currentTarget.querySelector('video')?.pause()
        }}>
          <summary>Alternate Hello recording</summary>
          <p className="muted">An isolated Hello example from AI4Bharat’s INCLUDE dataset.</p>
          <video className="recording-example" src={recordingUrl('HELLO-INCLUDE')} aria-label="INCLUDE Hello recording"
            controls muted playsInline preload="none" />
        </details>
      )}
      <div role="status" className="playback-status">
        {job && !job.signs.length && <p>No supported signs found.</p>}
        {job?.unknown.length > 0 && <p>Unsupported input: <span lang={language}>{job.unknown.join(' · ')}</span></p>}
        {sign && <p>{finished ? 'Finished' : `Sign ${index + 1} of ${job.signs.length}`} <strong lang={language}>{labelFor(sign, language)}</strong></p>}
      </div>
      {blocked && job.signs.length > 0 && (
        <button type="button" className="secondary" onClick={() => setAllowPartial(true)}>Play matched signs only</button>
      )}
      {error && <p role="alert">{error}</p>}
      {sign && !finished && (output === 'recording' ? (
        <video key={`${job.id}-${index}`} ref={video} className="sign-video" src={recordingUrl(sign)}
          aria-label={`ISL video: ${labelFor(sign, language)}`} muted playsInline autoPlay
          onLoadedMetadata={event => { event.currentTarget.playbackRate = speed }}
          onEnded={advance} onError={() => setError('The sign video could not be loaded.')} />
      ) : AvatarPlayer && (
        <Suspense fallback={<p role="status">Loading 3D preview…</p>}>
          <AvatarPlayer key={`${job.id}-${index}`} clip={catalog[sign][3]} onEnd={advance} speed={speed} paused={paused} />
        </Suspense>
      ))}
    </div>
  )
}
