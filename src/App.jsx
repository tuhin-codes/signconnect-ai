import { useState } from 'react'
import ConversationTimeline from './components/ConversationTimeline'
import Header from './components/Header'
import MainBox from './components/MainBox'
import ModeSwitch from './components/ModeSwitch'

export default function App() {
  const [mode, setMode] = useState('sign')
  return (
    <>
      <a className="skip-link" href="#main">Skip to main content</a>
      <Header />
      <main id="main" tabIndex={-1}>
        <div className="intro">
          <h1>Indian Sign Language</h1>
          <p>Isolated signs in English, Hindi and Telugu.</p>
        </div>
        <ModeSwitch mode={mode} setMode={setMode} />
        <MainBox mode={mode} />
        <ConversationTimeline />
        <details className="privacy">
          <summary>Privacy and device support</summary>
          <p>SignConnect processes camera frames in this browser. Conversation history is held in memory until you clear it or close the page.</p>
          <p>Voice input requires your permission. Your browser may send microphone audio to its speech recognition provider. SignConnect uses installed, local voices for spoken results.</p>
        </details>
        <p className="credits"><a href={`${import.meta.env.BASE_URL}ATTRIBUTION.md`}>Dataset and software attribution</a></p>
      </main>
    </>
  )
}
