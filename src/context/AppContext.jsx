import { useCallback, useRef, useState } from 'react'
import { AppContext } from './useApp'

export function AppProvider({ children }) {
  const [timeline, setTimeline] = useState([])
  const [language, setLanguage] = useState('en-IN')
  const nextId = useRef(0)

  const addToTimeline = useCallback((text, source, locale) => {
    const entry = { id: nextId.current++, text, source, locale, time: new Date() }
    setTimeline(previous => [...previous.slice(-99), entry])
  }, [])

  return (
    <AppContext.Provider value={{ timeline, addToTimeline, clearTimeline: () => setTimeline([]), language, setLanguage }}>
      {children}
    </AppContext.Provider>
  )
}
