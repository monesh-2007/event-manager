import { AlertTriangle, Check, Compass, Hammer, Loader2, Scale, ShieldQuestion, X } from 'lucide-react'

const ICONS = { mastermind: Compass, workhorse: Hammer, devils_advocate: ShieldQuestion, system: Scale }

function StatusIcon({ status }) {
  if (status === 'running') return <Loader2 className="h-4 w-4 animate-spin text-warn" aria-label="Running" />
  if (status === 'failed') return <X className="h-4 w-4 text-bad" aria-label="Failed" />
  return <Check className="h-4 w-4 text-ok" aria-label="Done" />
}

export default function PipelineTrace({ trace, maxRevisions = 2, compact = false }) {
  if (!trace?.length) {
    return <p className="text-sm text-muted">Waiting for the first agent to start…</p>
  }
  return (
    <ol className="relative space-y-3">
      <span className="absolute bottom-3 left-[17px] top-3 w-px bg-line" aria-hidden />
      {trace.map((s) => {
        const Icon = ICONS[s.agent] || AlertTriangle
        const revision = s.agent !== 'mastermind' && s.agent !== 'system' && s.iteration > 0
        return (
          <li key={s.id} className="relative flex gap-3">
            <span className={`relative z-10 flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-white/10 bg-[#1C1C22] ${s.status === 'running' ? 'agent-pulse' : ''}`}>
              <Icon className="h-4 w-4" aria-hidden />
            </span>
            <div className="min-w-0 flex-1 pt-1">
              <p className="flex flex-wrap items-center gap-x-2 text-sm font-semibold">
                {s.label}
                {revision && (
                  <span className="rounded-full bg-spot-soft px-2 py-0.5 text-xs font-medium text-spot">
                    revision {s.iteration}/{maxRevisions}
                  </span>
                )}
                <StatusIcon status={s.status} />
                {s.duration_ms != null && !compact && (
                  <span className="num text-xs font-normal text-muted">{(s.duration_ms / 1000).toFixed(1)}s</span>
                )}
              </p>
              <p className="text-sm text-muted">{s.message}</p>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
