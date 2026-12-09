import { useEffect, useMemo, useState } from 'react'
import { formatDate, localToday, offsetLabel } from '../utils'

const TONE = { High: 'bg-bad-soft text-bad', Medium: 'bg-warn-soft text-warn', Low: 'bg-spot-soft text-spot' }

export default function ChecklistView({ eventId, checklist }) {
  const key = `em-checked-${eventId}`
  const [done, setDone] = useState(() => {
    try {
      return new Set(JSON.parse(localStorage.getItem(key) || '[]'))
    } catch {
      return new Set()
    }
  })
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify([...done]))
    } catch {
      /* storage unavailable */
    }
  }, [done, key])

  const today = localToday()
  const items = useMemo(() => checklist.map((c, i) => ({ ...c, id: `${i}-${c.task}` })), [checklist])
  const toggle = (id) =>
    setDone((prev) => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })

  return (
    <div className="space-y-4">
      <p className="num text-sm text-muted">{done.size} of {items.length} done</p>
      {['High', 'Medium', 'Low'].map((p) => {
        const group = items.filter((c) => c.priority === p)
        if (!group.length) return null
        return (
          <section key={p} className="panel">
            <h3 className="flex items-center gap-2 border-b border-line px-4 py-3 text-sm font-semibold">
              <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${TONE[p]}`}>{p}</span>
              priority
            </h3>
            <ul className="divide-y divide-line">
              {group.map((c) => {
                const overdue = c.due_date < today && !done.has(c.id)
                return (
                  <li key={c.id}>
                    <label className="flex cursor-pointer items-start gap-3 px-4 py-3">
                      <input type="checkbox" checked={done.has(c.id)} onChange={() => toggle(c.id)}
                        className="mt-1 h-4 w-4 accent-[#E6FF33]" />
                      <span className="min-w-0 flex-1">
                        <span className={`block text-sm font-medium ${done.has(c.id) ? 'text-muted line-through' : ''}`}>{c.task}</span>
                        <span className="num block text-xs text-muted">
                          {formatDate(c.due_date, { day: 'numeric', month: 'short' })} · {offsetLabel(c.due_offset_days)}
                          {c.owner ? ` · ${c.owner}` : ''}
                        </span>
                      </span>
                      {overdue && <span className="shrink-0 rounded-full bg-bad-soft px-2 py-0.5 text-xs font-medium text-bad">Overdue</span>}
                    </label>
                  </li>
                )
              })}
            </ul>
          </section>
        )
      })}
    </div>
  )
}
