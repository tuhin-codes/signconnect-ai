import { useId, useState } from 'react'
import { useApp } from '../context/useApp'

export default function PredictionReview({ candidates, accepted, onClose }) {
  const { language, appendSign, draft } = useApp()
  const [choice, setChoice] = useState(accepted ? 0 : 'manual')
  const [correction, setCorrection] = useState('')
  const field = useId()
  const selected = choice === 'manual' ? { text: correction.trim(), locale: language } : candidates[choice]

  function confirm(event) {
    event.preventDefault()
    if (selected?.text && appendSign(selected)) onClose('Sign confirmed and added to the message draft.')
  }

  return (
    <form className="result review" aria-label="Review recognition" onSubmit={confirm}>
      <h3>{accepted ? 'Review this sign' : 'Unknown sign'}</h3>
      {accepted
        ? <strong lang={candidates[0].locale}>{candidates[0].text}</strong>
        : <p>The model did not accept a match. Correct it, review permitted suggestions, or skip this sign.</p>}
      {candidates[0]?.locale !== language && accepted && <p className="muted">English label</p>}
      <fieldset>
        <legend>{accepted ? 'Choose a suggested sign or enter a correction' : 'Review options'}</legend>
        {candidates.map(({ text, locale }, index) => (
          <label key={`${locale}-${text}`} className="check">
            <input type="radio" name={field} checked={choice === index} onChange={() => setChoice(index)} />
            <span lang={locale}>{text}</span>{index === 0 && accepted ? <span className="muted">Top suggestion</span> : null}
          </label>
        ))}
        <label className="check">
          <input type="radio" name={field} checked={choice === 'manual'} onChange={() => setChoice('manual')} />
          Enter my own correction
        </label>
      </fieldset>
      {choice === 'manual' && (
        <label className="stack">Corrected sign or text
          <input type="text" lang={language} maxLength={80} value={correction} onChange={event => setCorrection(event.target.value)} />
        </label>
      )}
      {draft.length >= 30 && <p>The draft is full. Save it or remove an entry before adding another sign.</p>}
      <div className="actions">
        <button type="submit" disabled={!selected?.text || draft.length >= 30}>Confirm and add to draft</button>
        <button type="button" className="secondary" onClick={() => onClose('Sign skipped. The message draft was not changed.')}>Skip sign</button>
      </div>
    </form>
  )
}
