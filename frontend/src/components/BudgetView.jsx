import { useMemo } from 'react'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { money } from '../utils'

const COLORS = ['#E6FF33', '#38BDF8', '#A855F7', '#FB7185', '#34D399', '#FACC15', '#22D3EE', '#C4B5FD', '#F4F4F6']

export default function BudgetView({ result, budget, currency }) {
  const groups = useMemo(() => {
    const map = new Map()
    for (const item of result.budget) {
      const g = map.get(item.category) || { category: item.category, total: 0, items: [] }
      g.total = Math.round((g.total + item.amount) * 100) / 100
      g.items.push(item)
      map.set(item.category, g)
    }
    return [...map.values()].sort((a, b) => b.total - a.total)
  }, [result])

  const used = Math.min(100, (result.budget_total / budget) * 100)

  return (
    <div className="space-y-4">
      <div className="panel p-4">
        <div className="mb-2 flex items-baseline justify-between text-sm">
          <span className="font-semibold">{money(result.budget_total, currency)} allocated</span>
          <span className="num text-muted">of {money(budget, currency)}</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-paper" role="img"
          aria-label={`${used.toFixed(0)} percent of the budget allocated`}>
          <div className="h-full rounded-full bg-spot transition-[width] duration-500" style={{ width: `${used}%` }} />
        </div>
        <p className="num mt-2 text-xs text-muted">
          {money(result.budget_remaining, currency)} unallocated · {money(result.cost_per_guest, currency)} per guest
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-[260px_1fr]">
        <div className="panel p-3">
          <div className="h-56" role="img" aria-label="Budget split by category">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={groups} dataKey="total" nameKey="category" innerRadius="58%" outerRadius="95%"
                  paddingAngle={2} stroke="none" isAnimationActive={false}>
                  {groups.map((g, i) => <Cell key={g.category} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Tooltip formatter={(v, n) => [money(v, currency), n]} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel divide-y divide-line">
          {groups.map((g, i) => (
            <details key={g.category} className="group px-4 py-3">
              <summary className="flex cursor-pointer list-none items-center gap-3 text-sm">
                <span className="h-3 w-3 shrink-0 rounded-sm" style={{ background: COLORS[i % COLORS.length] }} />
                <span className="flex-1 font-medium">{g.category}</span>
                <span className="num text-xs text-muted">{((g.total / result.budget_total) * 100).toFixed(0)}%</span>
                <span className="num w-24 text-right font-semibold">{money(g.total, currency)}</span>
              </summary>
              <ul className="mt-2 space-y-1 pl-6 text-sm text-muted">
                {g.items.map((it, k) => (
                  <li key={k} className="flex justify-between gap-3">
                    <span>{it.description || it.category}{it.notes ? ` — ${it.notes}` : ''}</span>
                    <span className="num shrink-0">{money(it.amount, currency, 2)}</span>
                  </li>
                ))}
              </ul>
            </details>
          ))}
        </div>
      </div>
    </div>
  )
}
