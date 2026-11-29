const modes = [
  { id: 'sign', title: 'Sign to text & speech', detail: 'Recognize an isolated sign with your camera' },
  { id: 'text', title: 'Text to sign', detail: 'Enter a supported word or phrase' },
  { id: 'library', title: 'Sign dictionary', detail: 'Search and watch recorded signs' },
  { id: 'voice', title: 'Voice to sign', detail: 'Speak, then review your transcript' },
]

export default function ModeSwitch({ mode, setMode }) {
  return (
    <nav className="mode-row" aria-label="Communication modes">
      {modes.map(({ id, detail, title }) => (
        <button className="mode-card" key={id} type="button" aria-pressed={mode === id} onClick={() => setMode(id)}>
          <strong>{title}</strong><span>{detail}</span>
        </button>
      ))}
    </nav>
  )
}
