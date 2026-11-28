import { lazy, Suspense, useState } from 'react'
import SignCamera from './SignCamera'

const ServerRecognition = import.meta.env.VITE_ENABLE_SERVER_RECOGNITION === '1'
  ? lazy(() => import('./ServerRecognition')) : null

export default function RecognitionWorkspace() {
  const [engine, setEngine] = useState('device')
  return (
    <>
      {ServerRecognition && (
        <div className="select-row">
          <label htmlFor="recognition-location">Recognition processing</label>
          <select id="recognition-location" value={engine} onChange={event => setEngine(event.target.value)}>
            <option value="device">On this device</option>
            <option value="server">Server (OpenHands experiment)</option>
          </select>
        </div>
      )}
      {engine === 'server' && ServerRecognition ? (
        <Suspense fallback={<p role="status">Loading server recognition…</p>}><ServerRecognition /></Suspense>
      ) : <SignCamera />}
    </>
  )
}
