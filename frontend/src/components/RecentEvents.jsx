import { money, formatDate } from '../utils'

const DOT = { completed: 'bg-ok', running: 'bg-warn', queued: 'bg-warn', failed: 'bg-bad' }

export default function RecentEvents({ events, activeId, onSelect }) {
  if (!events.length) return null
  return (
    <section className="panel p-3" aria-label="Recent plans">
      <h2 className="px-2 pb-2 pt-1 text-sm font-semibold">Recent plans</h2>
      <ul>
        {events.map((e) => (
          <li key={e.id}>
            <button onClick={() => onSelect(e.id)} aria-current={e.id === activeId}
              className={`flex w-full items-center gap-3 rounded-xl px-2 py-2 text-left text-sm transition hover:bg-[#1C1C22] ${e.id === activeId ? 'bg-spot-soft text-ink' : ''}`}>
              <span className={`h-2 w-2 shrink-0 rounded-full ${DOT[e.status] || 'bg-muted'}`} title={e.status} />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{e.event_type}</span>
                <span className="num block truncate text-xs text-muted">
                  {formatDate(e.event_date)} · {e.guest_count} guests · {money(e.budget, e.currency)}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
