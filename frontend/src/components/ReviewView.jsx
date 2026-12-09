import { CheckCircle2, XCircle } from 'lucide-react'

const SEVERITY = { critical: 'bg-bad-soft text-bad', major: 'bg-warn-soft text-warn', minor: 'bg-paper text-muted' }
const CATEGORY = { budget: 'Budget', schedule: 'Schedule', missing_essentials: 'Missing essentials', other: 'Other' }

export default function ReviewView({ event }) {
  const plan = event.master_plan
  return (
    <div className="space-y-4">
      {event.iterations?.map((it) => (
        <section key={it.iteration} className="panel p-4">
          <h3 className="flex flex-wrap items-center gap-2 text-sm font-semibold">
            {it.approved ? <CheckCircle2 className="h-4 w-4 text-ok" aria-hidden /> : <XCircle className="h-4 w-4 text-bad" aria-hidden />}
            {it.iteration === 0 ? 'First draft' : `Revision ${it.iteration}`}
            <span className="num font-normal text-muted">score {it.score}/100</span>
            <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${it.approved ? 'bg-ok-soft text-ok' : 'bg-bad-soft text-bad'}`}>
              {it.approved ? 'Approved' : 'Rejected'}
            </span>
          </h3>
          {it.issues.length > 0 ? (
            <ul className="mt-3 space-y-2">
              {it.issues.map((issue, i) => (
                <li key={i} className="text-sm">
                  <span className={`mr-2 rounded-full px-2 py-0.5 text-xs font-medium ${SEVERITY[issue.severity]}`}>{issue.severity}</span>
                  <span className="text-xs text-muted">{CATEGORY[issue.category]}</span>
                  <p className="mt-0.5">{issue.description}</p>
                  {issue.suggested_fix && <p className="text-xs text-muted">Fix: {issue.suggested_fix}</p>}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm text-muted">No issues found.</p>
          )}
        </section>
      ))}

      {plan && (
        <section className="panel p-4">
          <h3 className="text-sm font-semibold">Master plan</h3>
          <p className="mt-1 text-sm text-muted">{plan.event_summary}</p>
          <div className="mt-3 grid gap-4 sm:grid-cols-2">
            <div>
              <h4 className="text-xs font-semibold text-muted">Lead-time milestones</h4>
              <ul className="mt-1 space-y-1 text-sm">
                {plan.milestones.map((m, i) => (
                  <li key={i}><span className="num font-medium">{m.weeks_before_event}w before</span> · {m.name}</li>
                ))}
              </ul>
            </div>
            <div>
              <h4 className="text-xs font-semibold text-muted">Constraints</h4>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-sm">
                {plan.constraints.map((c, i) => <li key={i}>{c}</li>)}
              </ul>
            </div>
          </div>
        </section>
      )}

      {event.result?.assumptions?.length > 0 && (
        <section className="panel p-4">
          <h3 className="text-sm font-semibold">Assumptions</h3>
          <ul className="mt-1 list-disc space-y-1 pl-4 text-sm text-muted">
            {event.result.assumptions.map((a, i) => <li key={i}>{a}</li>)}
          </ul>
        </section>
      )}
    </div>
  )
}
