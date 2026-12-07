import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { compactUSD, money } from './design'

type Window = { start: string; end: string }
type Contribution = { net_sales: string; contribution_profit: string; margin_pct: string | null }
export type Comparison = {
  periods: { previous: Window; current: Window }
  previous_contribution: Contribution
  current_contribution: Contribution
  margin_bridge: { previous: string; current: string; change: string; components: Record<string, string> }
}

const names: Record<string,string> = {
  gross_cogs: 'Gross COGS', volume: 'Sales volume', mix: 'Sales mix', selling_prices: 'Selling prices',
  refunds: 'Refunds', discounts: 'Discounts', returned_inventory_recovery: 'Inventory recovery',
  variable_fulfillment: 'Fulfillment', new_or_unmatched: 'New cohorts',
  discontinued_or_unmatched: 'Discontinued cohorts', residual: 'Rounding residual',
}
const dollarsInMillions = (value: number) => `${value === 0 ? '' : value < 0 ? '−' : '+'}$${Math.abs(value / 1e6).toLocaleString('en-US', { maximumFractionDigits: 1 })}M`

export function bridgeRows(bridge: Comparison['margin_bridge']) {
  let cumulative = 0
  const ordered = Object.entries(bridge.components).sort((a,b) => Math.abs(Number(b[1])) - Math.abs(Number(a[1])))
  const material = ordered.slice(0, 4)
  const remainder = ordered.slice(4).reduce((sum, [, amount]) => sum + Math.round(Number(amount) * 100), 0)
  const movements: [string, number][] = material.map(([key, amount]) => [names[key] ?? key, Math.round(Number(amount) * 100)])
  if (remainder) movements.push(['Other drivers', remainder])
  const rows = movements.filter(([, change]) => change !== 0).map(([name, change]) => {
    const prior = cumulative
    cumulative += change
    return { name, change: change / 100, range: [Math.min(prior, cumulative) / 100, Math.max(prior, cumulative) / 100], total:false }
  })
  const change = Number(bridge.change)
  return { rows: [...rows, { name: 'Net change', change, range: [Math.min(0,change), Math.max(0,change)], total:true }],
    balanced: cumulative === Math.round(change * 100) && Math.round(Number(bridge.current) * 100) -
      Math.round(Number(bridge.previous) * 100) === cumulative }
}

export function ContributionBridge({ comparison }: { comparison: Comparison }) {
  const bridge = comparison.margin_bridge
  const { rows, balanced } = bridgeRows(bridge)
  return <section className="panel performance" aria-label="Contribution profit bridge">
    <header className="panel-header bridge-heading"><div><h2>Contribution profit bridge</h2>
      <span className="period-label">{comparison.periods.previous.start.slice(0,4)} → {comparison.periods.current.start.slice(0,4)} · USD</span></div>
      <strong className={Number(bridge.change)<0 ? 'adverse-text' : 'favorable-text'}>{compactUSD.format(Number(bridge.change))}</strong>
    </header>
    <div className="bridge-endpoints">
      <div><span>Prior contribution</span><strong>{compactUSD.format(Number(bridge.previous))}</strong></div>
      <div><span>Current contribution</span><strong>{compactUSD.format(Number(bridge.current))}</strong></div>
    </div>
    {balanced && <div className="bridge-chart" aria-hidden="true">
      <ResponsiveContainer width="100%" height={274}>
        <BarChart accessibilityLayer={false} data={rows} layout="vertical" margin={{ left: 0, right: 25, bottom: 3 }}>
          <CartesianGrid stroke="#e6ebee" horizontal={false} />
          <XAxis type="number" tickFormatter={dollarsInMillions} tick={{fontSize: 11, fill:'#526372'}} tickLine={false} axisLine={false} />
          <YAxis type="category" dataKey="name" width={112} tick={{fontSize: 11, fill:'#425465'}} tickLine={false} axisLine={false} />
          <Tooltip cursor={{fill:'#f2f6f5'}} formatter={(_, __, item) => [money(item.payload.change), 'Contribution effect']} />
          <Bar dataKey="range" barSize={21} isAnimationActive={false} radius={2}>
            {rows.map(row => <Cell key={row.name} fill={row.total ? '#193449' : row.change < 0 ? '#ac5951' : '#297d71'} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>}
    <p>{balanced ? 'Driver bars show cumulative change from prior contribution. The bridge describes recorded changes in profitability.' :
      'A complete reconciled visualization is unavailable. The reported components are listed below.'}</p>
    <details className="fact-details"><summary>Inspect the reconciled calculations</summary>
      <dl>
        <div><dt>Prior contribution profit</dt><dd>{money(bridge.previous)}</dd></div>
        {Object.entries(bridge.components).map(([key, amount])=><div key={key}><dt>{names[key] ?? key}</dt><dd>{money(amount)}</dd></div>)}
        <div><dt>Current contribution profit</dt><dd>{money(bridge.current)}</dd></div>
      </dl>
    </details>
  </section>
}
