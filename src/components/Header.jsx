import { useApp } from '../context/useApp'
import { languages } from '../sign/catalog'

export default function Header() {
  const { language, setLanguage } = useApp()
  return (
    <header className="header">
      <div className="header-inner">
        <span className="brand"><span className="mark" aria-hidden="true">SC</span> SignConnect</span>
        <div className="language">
          <label htmlFor="session-language">Language</label>
          <select id="session-language" value={language} onChange={event => setLanguage(event.target.value)}>
            {Object.entries(languages).map(([id, { name }]) => <option key={id} value={id} lang={id}>{name}</option>)}
          </select>
        </div>
      </div>
    </header>
  )
}
