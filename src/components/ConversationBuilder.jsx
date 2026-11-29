import { useState } from 'react'
import { useApp } from '../context/useApp'
import { speakMessage } from '../sign/speech'

export default function ConversationBuilder() {
  const { draft, appendSign, updateSign, removeSign, clearDraft, addToTimeline, language } = useApp()
  const [manual, setManual] = useState('')
  const [feedback, setFeedback] = useState('')
  const [error, setError] = useState('')
  const text = draft.map(item => item.text.trim()).filter(Boolean).join(' ')
  const locale = draft.find(item => item.text.trim())?.locale ?? language
  const speechLocale = draft.every(item => item.locale === locale) ? locale : language

  return (
    <section className="panel" aria-labelledby="draft-title">
      <h2 id="draft-title">Message builder</h2>
      <p className="muted">Review each entry, then save the text or speak the draft. Signs are joined in the order you confirm them.</p>
      <form className="actions" onSubmit={event => {
        event.preventDefault()
        if (appendSign({ text: manual, locale: language })) {
          setManual('')
          setFeedback('Text added to the draft.')
        }
      }}>
        <label className="stack input-grow">Add text manually
          <input lang={language} type="text" value={manual} maxLength={80} onChange={event => setManual(event.target.value)} />
        </label>
        <button type="submit" className="secondary" disabled={!manual.trim() || draft.length >= 30}>Add text to draft</button>
      </form>
      {draft.length > 0 && (
        <ol className="draft-items">
          {draft.map(({ id, text, locale }, index) => (
            <li key={id}>
              <label className="stack input-grow">Entry {index + 1}
                <input lang={locale} type="text" value={text} maxLength={80} onChange={event => updateSign(id, event.target.value)} />
              </label>
              <button type="button" className="secondary" aria-label={`Remove entry ${index + 1}`}
                onClick={() => removeSign(id)}>Remove</button>
            </li>
          ))}
        </ol>
      )}
      <p><strong>Message preview</strong></p>
      <p className="message-preview" lang={speechLocale}>{text || 'Your message will appear here.'}</p>
      <div className="actions">
        <button type="button" disabled={!text} onClick={() => {
          addToTimeline(text, 'Reviewed signs / text', speechLocale)
          clearDraft()
          setFeedback('Message added to the conversation.')
        }}>Save message</button>
        <button type="button" className="secondary" disabled={!text} onClick={() => {
          setError('')
          speakMessage(draft, setError)
        }}>Speak draft</button>
        <button type="button" className="secondary" disabled={!draft.length} onClick={() => {
          clearDraft()
          setFeedback('Message draft cleared.')
        }}>Clear draft</button>
      </div>
      <p role="status">{feedback}</p>
      {error && <p role="alert">{error}</p>}
    </section>
  )
}
