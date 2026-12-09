import { duration } from '../utils'

export default function ScheduleView({ schedule }) {
  return (
    <ol className="panel divide-y divide-line">
      {schedule.map((s, i) => (
        <li key={`${s.start_time}-${i}`} className="flex gap-4 px-4 py-3 sm:gap-6">
          <div className="num w-28 shrink-0 text-sm sm:w-36">
            <span className="font-semibold">{s.start_time}–{s.end_time}</span>
            <span className="block text-xs text-muted">{duration(s.duration_minutes)}</span>
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium">{s.activity}</p>
            <p className="text-xs text-muted">{s.owner}</p>
          </div>
        </li>
      ))}
    </ol>
  )
}
