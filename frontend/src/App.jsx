import { useCallback, useEffect, useState } from 'react'
import { CalendarCheck, FlaskConical } from 'lucide-react'
import { api } from './api'
import EventForm from './components/EventForm'
import PipelineTrace from './components/PipelineTrace'
import RecentEvents from './components/RecentEvents'
import ResultView from './components/ResultView'

const LAST_KEY = 'em-last-event'
const readLast = () => {
  try {
    return localStorage.getItem(LAST_KEY)
  } catch {
    return null
  }
}

export default function App() {
  const [health, setHealth] = useState(null)
  const [recent, setRecent] = useState([])
  const [eventId, setEventId] = useState(readLast)
  const [event, setEvent] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState(null)
  const [loadError, setLoadError] = useState(null)

  const loadRecent = useCallback(() => api.listEvents().then(setRecent).catch(() => {}), [])

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null))
    loadRecent()
  }, [loadRecent])

  const select = useCallback((id) => {
    setEvent(null)
    setLoadError(null)
    setEventId(id)
    try {
      id ? localStorage.setItem(LAST_KEY, id) : localStorage.removeItem(LAST_KEY)
    } catch {
      /* storage unavailable */
    }
  }, [])

  // Poll while the pipeline is running; the backend persists progress after every agent step.
  useEffect(() => {
    if (!eventId) return undefined
    let cancelled = false
    let timer
    let failures = 0
    const tick = async () => {
      try {
        const data = await api.getEvent(eventId)
        if (cancelled) return
        failures = 0
        setEvent(data)
        if (data.status === 'queued' || data.status === 'running') timer = setTimeout(tick, 1500)
        else loadRecent()
      } catch (err) {
        if (cancelled) return
        if (err.status === 404) {
          select(null)
          return
        }
        failures += 1
        if (failures < 5) timer = setTimeout(tick, 2500)
        else setLoadError(err.message)
      }
    }
    tick()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [eventId, loadRecent, select])

  const submit = async (payload) => {
    setSubmitting(true)
    setFormError(null)
    try {
      const created = await api.createEvent(payload)
      select(created.id)
      loadRecent()
    } catch (err) {
      setFormError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  const running = event && (event.status === 'queued' || event.status === 'running')

  return (
    <div className="mx-auto max-w-6xl px-4 pb-16 sm:px-6">
      <header className="flex items-center justify-between py-5">
        <h1 className="flex items-center gap-2 text-xl font-bold">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-ink text-white">
            <CalendarCheck className="h-5 w-5" aria-hidden />
          </span>
          Event Manager AI
        </h1>
        {health?.demo_mode && (
          <span className="flex items-center gap-1.5 rounded-full bg-warn-soft px-3 py-1 text-xs font-medium text-warn"
            title="No LLM_API_KEY is set, so templated demo agents are used. The first draft is deliberately flawed to show the review loop.">
            <FlaskConical className="h-3.5 w-3.5" aria-hidden /> Demo mode
          </span>
        )}
      </header>

      <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
        <aside className="space-y-4 lg:sticky lg:top-4 lg:self-start">
          <EventForm onSubmit={submit} busy={submitting || !!running} error={formError} />
          <RecentEvents events={recent} activeId={eventId} onSelect={select} />
        </aside>

        <main aria-live="polite">
          {loadError && <p role="alert" className="rounded-lg bg-bad-soft px-4 py-3 text-sm text-bad">{loadError}</p>}

          {!eventId && !loadError && (
            <div className="panel p-8">
              <h2 className="text-2xl font-bold">Three agents plan it, then try to break it.</h2>
              <p className="mt-2 max-w-prose text-sm text-muted">
                Enter the event type, date, budget and guest count. The Mastermind drafts the plan, the Workhorse builds the
                schedule, budget and checklist, and the Devil’s Advocate audits the result. Rejected drafts are revised up to
                {` ${health?.max_revisions ?? 2} `}times.
              </p>
            </div>
          )}

          {eventId && !event && !loadError && <p className="text-sm text-muted">Loading plan…</p>}

          {event && (event.status === 'queued' || event.status === 'running') && (
            <div className="panel p-6">
              <h2 className="text-lg font-semibold">Planning {event.event_type.toLowerCase()}</h2>
              <p className="mb-5 text-sm text-muted">This usually takes under a minute. You can leave this page and come back.</p>
              <PipelineTrace trace={event.trace} maxRevisions={health?.max_revisions ?? 2} />
            </div>
          )}

          {event?.status === 'failed' && (
            <div role="alert" className="panel border-bad/40 p-6">
              <h2 className="text-lg font-semibold text-bad">Planning failed</h2>
              <p className="mt-1 text-sm">{event.error || 'An unknown error occurred.'}</p>
              {event.trace?.length > 0 && <div className="mt-5"><PipelineTrace trace={event.trace} compact /></div>}
            </div>
          )}

          {event?.status === 'completed' && event.result && <ResultView key={event.id} event={event} />}
        </main>
      </div>
    </div>
  )
}
