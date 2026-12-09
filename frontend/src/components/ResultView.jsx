import { useState } from 'react'
import { AlertTriangle, BadgeCheck } from 'lucide-react'
import BudgetView from './BudgetView'
import ChecklistView from './ChecklistView'
import ReviewView from './ReviewView'
import ScheduleView from './ScheduleView'
import { formatDate, money } from '../utils'

const TABS = [
  ['schedule', 'Schedule'],
  ['budget', 'Budget'],
  ['checklist', 'Checklist'],
  ['review', 'Review'],
]

export default function ResultView({ event }) {
  const [tab, setTab] = useState('schedule')
  const { result, critique } = event
  const approved = event.outcome === 'approved'
  const revisions =
    event.revisions_used === 0 ? 'on the first draft' : `after ${event.revisions_used} revision${event.revisions_used > 1 ? 's' : ''}`

  return (
    <div className="space-y-4">
      <header className="panel card-enter flex flex-wrap items-center gap-x-6 gap-y-2 p-4">
        <div className="min-w-0 flex-1">
          <h2 className="truncate text-xl font-bold">{event.event_type}</h2>
          <p className="num text-sm text-muted">
            {formatDate(event.event_date, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })} · {event.guest_count} guests
            · {money(event.budget, event.currency)}{event.location ? ` · ${event.location}` : ''}
          </p>
        </div>
        <div className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm ${approved ? 'bg-ok-soft text-ok' : 'bg-warn-soft text-warn'}`}>
          {approved ? <BadgeCheck className="h-5 w-5" aria-hidden /> : <AlertTriangle className="h-5 w-5" aria-hidden />}
          <span>
            <strong className="block">{approved ? 'Approved' : 'Needs your review'}</strong>
            <span className="num text-xs">Score {critique.score}/100 · {revisions}</span>
          </span>
        </div>
      </header>

      {!approved && (
        <p role="status" className="rounded-lg bg-warn-soft px-4 py-3 text-sm text-warn">
          The Devil’s Advocate still had open issues after the maximum of {event.revisions_used} revisions. Check the Review tab before relying on this plan.
        </p>
      )}

      <div role="tablist" aria-label="Plan sections" className="flex gap-1 border-b border-line">
        {TABS.map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
            className={`-mb-px border-b-2 px-4 py-2 text-sm font-medium transition ${tab === id ? 'border-spot bg-spot-soft text-spot' : 'border-transparent text-muted hover:text-ink'}`}>
            {label}
          </button>
        ))}
      </div>

      <div role="tabpanel" className="card-enter">
        {tab === 'schedule' && <ScheduleView schedule={result.schedule} />}
        {tab === 'budget' && <BudgetView result={result} budget={event.budget} currency={event.currency} />}
        {tab === 'checklist' && <ChecklistView eventId={event.id} checklist={result.checklist} />}
        {tab === 'review' && <ReviewView event={event} />}
      </div>
    </div>
  )
}
