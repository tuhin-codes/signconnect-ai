import { lazy, Suspense, useState } from 'react'
import SignCamera from './SignCamera'

const ServerRecognition = import.meta.env.VITE_ENABLE_SERVER_RECOGNITION === '1'
  ? lazy(() => import('./ServerRecognition')) : null

export default function RecognitionWorkspace() {
  const [engine, setEngine] = useState('cross-dataset')
  return (
    <>
      <div className="select-row">
        <label htmlFor="recognition-model">Recognition model</label>
        <select id="recognition-model" value={engine} onChange={event => setEngine(event.target.value)}>
          <option value="cross-dataset">On device · V2.6 cross-dataset, four signs</option>
          <option value="legacy">On device · V2.5 legacy, eight signs</option>
          {ServerRecognition && <option value="server">Server · OpenHands experiment</option>}
        </select>
      </div>
      {engine === 'server' && ServerRecognition ? (
        <Suspense fallback={<p role="status">Loading server recognition…</p>}><ServerRecognition /></Suspense>
      ) : <SignCamera key={engine} profile={engine} />}
    </>
  )
}
