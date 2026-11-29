import { useApp } from '../context/useApp'

export default function ConversationTimeline() {
  const { timeline, clearTimeline } = useApp()
  return (
    <section className="panel" aria-labelledby="timeline-title">
      <div className="heading-row">
        <h2 id="timeline-title">Conversation</h2>
        <button type="button" className="secondary" onClick={clearTimeline} disabled={!timeline.length}>Clear history</button>
      </div>
      {timeline.length === 0 && <p className="muted">Confirmed messages appear here for this session.</p>}
      <ol className="timeline">
        {timeline.map(({ id, text, source, time, locale }) => (
          <li key={id}>
            <p lang={locale}>{text}</p>
            <span>{source} · <time dateTime={time.toISOString()}>{time.toLocaleTimeString()}</time></span>
          </li>
        ))}
      </ol>
    </section>
  )
}
