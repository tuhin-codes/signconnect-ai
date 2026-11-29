import { useCallback, useRef, useState } from 'react'
import { AppContext } from './useApp'

export function AppProvider({ children }) {
  const [timeline, setTimeline] = useState([])
  const [draft, setDraft] = useState([])
  const [playbackSpeed, setPlaybackSpeed] = useState(1)
  const [language, setLanguage] = useState('en-IN')
  const nextId = useRef(0)

  const addToTimeline = useCallback((text, source, locale) => {
    const entry = { id: nextId.current++, text, source, locale, time: new Date() }
    setTimeline(previous => [...previous.slice(-99), entry])
  }, [])

  function appendSign({ text, locale }) {
    const safeText = text.trim().slice(0, 80)
    if (!safeText || draft.length >= 30) return false
    const entry = { id: nextId.current++, text: safeText, locale }
    setDraft(previous => previous.length < 30 ? [...previous, entry] : previous)
    return true
  }

  return (
    <AppContext.Provider value={{ timeline, addToTimeline, clearTimeline: () => setTimeline([]), language, setLanguage,
      draft, appendSign, playbackSpeed, setPlaybackSpeed,
      clearDraft: () => setDraft([]),
      removeSign: id => setDraft(previous => previous.filter(entry => entry.id !== id)),
      updateSign: (id, text) => setDraft(previous => previous.map(entry => entry.id === id ? { ...entry, text } : entry)),
    }}>
      {children}
    </AppContext.Provider>
  )
}
