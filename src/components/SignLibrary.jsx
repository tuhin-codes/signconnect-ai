import { useId, useRef, useState } from 'react'
import { useApp } from '../context/useApp'
import { labelFor } from '../sign/catalog'
import { library, searchLibrary } from '../sign/library'
import { recordingUrl } from '../sign/recordings'

const categories = [...new Set(library.map(entry => entry.category))].sort()

export default function SignLibrary({ onUse }) {
  const { language, playbackSpeed } = useApp()
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('')
  const [selected, setSelected] = useState(null)
  const preview = useRef(null)
  const id = useId()
  const entries = searchLibrary(query, category, language)
  const label = selected && labelFor(selected.id, language)

  return (
    <div className="sign-library">
      {!onUse && <h2>Recorded sign dictionary</h2>}
      <div className="actions">
        <label className="stack input-grow" htmlFor={`${id}-search`}>Search English, Hindi or Telugu
          <input id={`${id}-search`} type="search" value={query} maxLength={80}
            placeholder="Hello, नमस्ते, నమస్తే" onChange={event => setQuery(event.target.value)} />
        </label>
        <label className="stack" htmlFor={`${id}-category`}>Category
          <select id={`${id}-category`} value={category} onChange={event => setCategory(event.target.value)}>
            <option value="">All categories</option>
            {categories.map(name => <option key={name}>{name}</option>)}
          </select>
        </label>
      </div>
      <p role="status">{entries.length} {entries.length === 1 ? 'recording' : 'recordings'} found</p>
      {selected && (
        <div className="result" aria-label="Recording preview">
          <h3 lang={language}>{label}</h3>
          <p className="muted">{selected.dataset} · CC BY 4.0 · Isolated sign</p>
          <video className="recording-example" ref={preview} key={selected.id} src={recordingUrl(selected.id)}
            aria-label={`Dictionary recording: ${label}`} controls playsInline preload="metadata" muted autoPlay
            onLoadedMetadata={event => { event.currentTarget.playbackRate = playbackSpeed }} />
          <div className="actions">
            {onUse && <button type="button" onClick={() => {
              preview.current?.pause()
              onUse(label)
              setSelected(null)
            }}>Insert into input</button>}
            <button type="button" className="secondary" onClick={() => setSelected(null)}>Close recording</button>
          </div>
        </div>
      )}
      {!!entries.length && (
        <ul className="word-list" aria-label="Dictionary results">
          {entries.map(entry => (
            <li key={entry.id}>
              <button type="button" className="secondary" lang={language} aria-pressed={selected?.id === entry.id}
                onClick={() => {
                  if (selected?.id === entry.id) return
                  preview.current?.pause()
                  setSelected(entry)
                }}>{labelFor(entry.id, language)}</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
