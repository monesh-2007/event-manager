import { useState } from 'react'
import { Loader2, Sparkles } from 'lucide-react'
import { localToday } from '../utils'

const CURRENCIES = ['USD', 'INR', 'EUR', 'GBP', 'AUD', 'CAD', 'AED', 'SGD']
const SUGGESTIONS = ['Wedding reception', 'Corporate offsite', 'Product launch', 'Birthday party', 'Conference', 'Charity gala']

function Label({ htmlFor, children, hint }) {
  return (
    <label htmlFor={htmlFor} className="mb-1 flex items-baseline justify-between text-sm font-medium">
      {children}
      {hint && <span className="text-xs font-normal text-muted">{hint}</span>}
    </label>
  )
}

export default function EventForm({ onSubmit, busy, error }) {
  const [form, setForm] = useState({
    event_type: '',
    event_date: '',
    budget: '',
    currency: 'USD',
    guest_count: '',
    location: '',
    notes: '',
  })
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  const submit = (e) => {
    e.preventDefault()
    onSubmit({
      event_type: form.event_type.trim(),
      event_date: form.event_date,
      budget: Number(form.budget),
      currency: form.currency,
      guest_count: parseInt(form.guest_count, 10),
      location: form.location.trim() || null,
      notes: form.notes.trim() || null,
    })
  }

  return (
    <form onSubmit={submit} className="panel space-y-4 p-5" aria-busy={busy}>
      <h2 className="text-lg font-semibold">Event brief</h2>

      <div>
        <Label htmlFor="event_type">Event type</Label>
        <input id="event_type" list="event-types" required minLength={2} maxLength={120} className="field"
          placeholder="e.g. Wedding reception" value={form.event_type} onChange={set('event_type')} />
        <datalist id="event-types">{SUGGESTIONS.map((s) => <option key={s} value={s} />)}</datalist>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <Label htmlFor="event_date">Date</Label>
          <input id="event_date" type="date" required min={localToday()} className="field"
            value={form.event_date} onChange={set('event_date')} />
        </div>
        <div>
          <Label htmlFor="guest_count">Guests</Label>
          <input id="guest_count" type="number" required min={1} max={100000} step={1} inputMode="numeric"
            className="field num" placeholder="120" value={form.guest_count} onChange={set('guest_count')} />
        </div>
      </div>

      <div>
        <Label htmlFor="budget">Total budget</Label>
        <div className="flex gap-2">
          <select aria-label="Currency" className="field w-24 shrink-0" value={form.currency} onChange={set('currency')}>
            {CURRENCIES.map((c) => <option key={c}>{c}</option>)}
          </select>
          <input id="budget" type="number" required min={1} step="0.01" inputMode="decimal" className="field num"
            placeholder="20000" value={form.budget} onChange={set('budget')} />
        </div>
      </div>

      <div>
        <Label htmlFor="location" hint="Optional">Location</Label>
        <input id="location" maxLength={200} className="field" placeholder="City or venue"
          value={form.location} onChange={set('location')} />
      </div>

      <div>
        <Label htmlFor="notes" hint="Optional">Notes</Label>
        <textarea id="notes" rows={3} maxLength={2000} className="field resize-none"
          placeholder="Theme, dietary needs, must-haves…" value={form.notes} onChange={set('notes')} />
      </div>

      {error && (
        <p role="alert" className="whitespace-pre-line rounded-md bg-bad-soft px-3 py-2 text-sm text-bad">{error}</p>
      )}

      <button type="submit" disabled={busy}
        className="flex w-full items-center justify-center gap-2 rounded-xl bg-spot px-4 py-2.5 text-sm font-bold text-[#09090B] shadow-[0_0_18px_rgba(230,255,51,0.12)] transition hover:brightness-105 disabled:cursor-not-allowed disabled:opacity-60">
        {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <Sparkles className="h-4 w-4" aria-hidden />}
        {busy ? 'Planning…' : 'Plan this event'}
      </button>
    </form>
  )
}
