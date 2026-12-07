import { lazy, Suspense, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Metric, Notice, PageHeading, classificationLabel, compactUSD, money } from './design'
import { equalYearComparison } from './reporting-period'
import type { Comparison } from './performance'

interface Period {
  start_date: string
  end_date_exclusive: string
  net_sales: string
  contribution_profit: string
  contribution_margin_pct?: string
}

interface EnterpriseOverview {
  status: 'generated'
  enterprise_name: string
  currency: 'USD'
  store_count: number
  vendor_count: number
  product_count: number
  fact_count: number
  fact_counts: Record<string, number>
  full_period: Period
  latest_complete_12_months?: Period
}

const ContributionBridge = lazy(() => import('./performance').then(module => ({ default:module.ContributionBridge })))

type OverviewData = EnterpriseOverview | { status: 'uninitialized' }
type OverviewState = OverviewData | { status: 'loading' | 'error' }

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const integer = new Intl.NumberFormat('en-US')
const day = new Intl.DateTimeFormat('en-US', { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' })

const facts: Record<string, string> = {
  purchase_order: 'Purchase orders',
  purchase_line: 'Purchase order lines',
  invoice: 'Supplier invoices',
  invoice_line: 'Invoice lines',
  adjustment: 'Invoice adjustments',
  payment: 'Payments',
  allocation: 'Payment allocations',
  expense: 'Operating expense records',
  sale: 'Aggregated sales records',
  fulfillment: 'Fulfillment records',
  refund: 'Returns and refunds',
}

export async function fetchOverview(signal: AbortSignal): Promise<OverviewData> {
  const response = await fetch('/api/v1/enterprise/overview', { signal, cache: 'no-store' })
  if (!response.ok) throw new Error('Enterprise overview is unavailable')
  const data: OverviewData = await response.json()
  if (data.status !== 'generated' && data.status !== 'uninitialized') {
    throw new Error('Invalid enterprise response')
  }
  return data
}

export function formatPeriod(period: Period) {
  const end = new Date(period.end_date_exclusive)
  end.setUTCDate(end.getUTCDate() - 1)
  return `${day.format(new Date(period.start_date))} – ${day.format(end)}`
}

function PeriodSection({ title, period }: { title: string; period: Period }) {
  return (
    <section className="panel" aria-label={title}>
      <div className="panel-header">
        <h2>{title}</h2>
        <div className="period-label">{formatPeriod(period)}</div>
      </div>
      <dl>
        <div><dt>Net sales</dt><dd>{usd.format(Number(period.net_sales))}</dd></div>
        <div><dt>Contribution profit</dt><dd>{usd.format(Number(period.contribution_profit))}</dd></div>
        <div><dt>Contribution margin</dt><dd>{period.contribution_margin_pct ? `${period.contribution_margin_pct}%` : 'Unavailable'}</dd></div>
      </dl>
    </section>
  )
}

export function OverviewContent({ state }: { state: OverviewState }) {
  if (state.status === 'loading') return <p role="status">Loading enterprise overview…</p>
  if (state.status === 'error') return <p role="alert">Could not load the enterprise overview. Refresh to try again.</p>
  if (state.status === 'uninitialized') return <p>Generate a synthetic dataset to view enterprise metrics.</p>
  if (state.status !== 'generated') return null

  return (
    <div className="overview">
      <div>
        <h2 className="enterprise-name">{state.enterprise_name}</h2>
        <p className="period-label">Reporting period {formatPeriod(state.full_period)} · {state.currency}</p>
      </div>
      <div className="period-grid">
        {state.latest_complete_12_months ? (
          <PeriodSection title="Latest complete 12 months" period={state.latest_complete_12_months} />
        ) : (
          <section className="panel" aria-label="Latest complete 12 months">
            <div className="panel-header"><h2>Latest complete 12 months</h2></div>
            <p>The reporting period contains fewer than 12 months.</p>
          </section>
        )}
        <PeriodSection title="Full reporting period" period={state.full_period} />
      </div>
      <section className="panel" aria-label="Dataset scale">
        <div className="panel-header"><h2>Dataset scale</h2></div>
        <dl>
          <div><dt>Stores</dt><dd>{integer.format(state.store_count)}</dd></div>
          <div><dt>Vendors</dt><dd>{integer.format(state.vendor_count)}</dd></div>
          <div><dt>Products</dt><dd>{integer.format(state.product_count)}</dd></div>
          <div><dt>Fact records</dt><dd>{integer.format(state.fact_count)}</dd></div>
        </dl>
        <details className="fact-details">
          <summary>Fact records by type</summary>
          <dl>
            {Object.entries(state.fact_counts).map(([key, count]) => (
              <div key={key}><dt>{facts[key] ?? key}</dt><dd>{integer.format(count)}</dd></div>
            ))}
          </dl>
        </details>
      </section>
    </div>
  )
}

export function useOverview() {
  const [state, setState] = useState<OverviewState>({ status: 'loading' })
  useEffect(() => {
    const controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(8000)])
    void fetchOverview(signal).then(
      (data) => { if (!controller.signal.aborted) setState(data) },
      () => { if (!controller.signal.aborted) setState({ status: 'error' }) },
    )
    return () => controller.abort()
  }, [])

  return state
}

type ExecutivePortfolio = { totals:Record<string,string>; unique_exposures:number; items:{
  id:string; title:string; owner:string; category:string; exposures:{classification:string; amount:string}[]
}[] }

function delta(previous:string, current:string) {
  const base = Number(previous)
  if (!base) return undefined
  const change = (Number(current) - base) / Math.abs(base)
  return new Intl.NumberFormat('en-US',{style:'percent',signDisplay:'exceptZero',maximumFractionDigits:2}).format(change)
}

export function ExecutiveMetrics({ period, comparison, exposures }: {
  period:Period; comparison?:Comparison; exposures?:number
}) {
  const previous = comparison?.previous_contribution
  return <dl className="metrics-grid">
    <Metric label="Net sales" value={compactUSD.format(Number(period.net_sales))}
      detail={previous ? `${delta(previous.net_sales, period.net_sales) ?? 'Comparison unavailable'} year over year` : undefined} />
    <Metric label="Contribution profit" value={compactUSD.format(Number(period.contribution_profit))}
      detail={previous ? `${delta(previous.contribution_profit, period.contribution_profit) ?? 'Comparison unavailable'} year over year` : undefined} />
    <Metric label="Contribution margin" value={period.contribution_margin_pct ? `${period.contribution_margin_pct}%` : 'Unavailable'}
      detail={previous?.margin_pct != null ? `${previous.margin_pct}% in prior period` : undefined} />
    <Metric label="Verified economic exposures" value={exposures === undefined ? '—' : integer.format(exposures)}
      detail="Active dataset · eligible exposures" />
  </dl>
}

export function ExecutiveOverview() {
  const state = useOverview()
  const [comparison, setComparison] = useState<Comparison>()
  const [comparisonState,setComparisonState] = useState<'loading'|'error'|'unavailable'|'ready'>('loading')
  const [portfolio, setPortfolio] = useState<ExecutivePortfolio>()
  const [portfolioError,setPortfolioError] = useState(false)
  const [retry,setRetry] = useState(0)
  useEffect(() => {
    if (state.status !== 'generated') return
    const controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(20000)])
    const fetchJSON = async (path:string, options:RequestInit = {}) => {
      const response = await fetch('/api/v1'+path, {...options, signal})
      if (!response.ok) throw new Error('Response unavailable')
      return response.json()
    }
    setPortfolioError(false)
    void fetchJSON('/opportunities?limit=3&state=eligible').then(setPortfolio, () => {if (!controller.signal.aborted) setPortfolioError(true)})
    const window = state.latest_complete_12_months && equalYearComparison(state.full_period.start_date, state.latest_complete_12_months)
    if (window) {
      setComparisonState('loading')
      void fetchJSON('/analytics/comparison', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(window)})
        .then(result => { if (!controller.signal.aborted) {setComparison(result);setComparisonState('ready')} },
              () => {if (!controller.signal.aborted) setComparisonState('error')})
    } else setComparisonState('unavailable')
    return () => controller.abort()
  }, [state,retry])

  const primary = state.status === 'generated' ? state.latest_complete_12_months ?? state.full_period : undefined
  return <main className="content">
    <PageHeading section={state.status === 'generated' ? state.enterprise_name : undefined} title="Executive Overview"
      description={primary ? `${formatPeriod(primary)} · USD · ${state.status === 'generated' && state.latest_complete_12_months ? 'Latest complete 12 months' : 'Full reporting period'}` : undefined}
      action={<Link className="action primary" to="/investigations?preset=margin">Investigate margin decline <span aria-hidden="true">→</span></Link>} />
    {primary ? <>
      <ExecutiveMetrics period={primary} comparison={comparison} exposures={portfolio?.unique_exposures} />
      <div className="executive-grid">
        {comparison ? <Suspense fallback={<Notice>Loading the contribution bridge…</Notice>}><ContributionBridge comparison={comparison} /></Suspense> : <section className="panel">
          <header className="panel-header"><h2>Contribution profit bridge</h2></header>
          <Notice kind={comparisonState==='error' ? 'alert' : 'status'}>{comparisonState==='loading' ? 'Retrieving comparative financial results…' :
            comparisonState==='error' ? 'Comparative results could not be loaded.' : 'The active dataset does not contain two complete comparable annual periods.'}</Notice>
        </section>}
        <div className="overview-side"><section className="panel exposure-summary" aria-label="Verified exposure summary">
          <header className="panel-header"><h2>Verified exposures</h2><span className="period-label">Active dataset · classified separately</span></header>
          {portfolio ? <dl>
            {['observed_historical_loss','preventable_outstanding_payment','observed_policy_variance'].map(key=>
              <div key={key}><dt>{classificationLabel(key)}</dt><dd>{portfolio.totals[key] === undefined ? 'None verified' : money(portfolio.totals[key])}</dd></div>)}
            <div><dt>Actual realized benefit</dt><dd>Unavailable</dd></div>
          </dl> : <Notice kind={portfolioError ? 'alert' : 'status'}>{portfolioError ? 'Verified exposure totals could not be loaded.' : 'Loading verified exposures…'}</Notice>}
          <Link className="action secondary panel-action" to="/opportunities">View portfolio →</Link>
        </section>
        <section className="panel priorities" aria-label="Management priorities">
        <header className="panel-header"><h2>Management priorities</h2><Link className="investigation-link" to="/opportunities">All opportunities</Link></header>
        {!portfolio ? <Notice>{portfolioError ? 'Priorities are unavailable.' : 'Loading priorities…'}</Notice> :
          !portfolio.items.length ? <p>There are no verified opportunities to prioritize. <Link className="investigation-link" to="/audit">Screen for findings</Link>.</p> :
          <ul>{portfolio.items.map(item=><li key={item.id}>
            <Link to={`/opportunities?opportunity=${item.id}`}><strong>{item.title}</strong><span>{item.owner}</span></Link>
            <div>{item.exposures.map(entry=><span key={entry.classification}>{money(entry.amount)} <small>{classificationLabel(entry.classification)}</small></span>)}</div>
          </li>)}</ul>}
      </section>
        </div>
      </div>
      {(portfolioError || comparisonState==='error') && <button type="button" className="panel-action" onClick={()=>setRetry(v=>v+1)}>Retry dashboard data</button>}
      <details className="panel fact-details snapshot"><summary>Full-period figures and dataset details</summary><OverviewContent state={state}/></details>
    </> : <OverviewContent state={state} />}
  </main>
}
