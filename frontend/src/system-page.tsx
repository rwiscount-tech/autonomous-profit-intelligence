import { useEffect, useState } from 'react'
import { Notice, PageHeading, count } from './design'
import { formatPeriod, useOverview } from './overview'
import { requestInvestigation } from './investigations'
import type { SystemState } from './system'
import phase7 from './phase7-summary.json'
import confirmation from './phase7b-summary.json'

type Capabilities = { live_available: boolean; live_explanation: string; model?: string }
type Analytics = { expense:string[]; procurement:string[]; margin:string[]; financial_modeling:string[] }

type Stage = {precision:number|null; recall:number|null; financial_mae_usd_all_genuine:string}
const pct = (value:number|null) => value === null ? 'Unavailable' :
  new Intl.NumberFormat('en-US',{style:'percent',maximumFractionDigits:1}).format(value)

export function Phase7Evaluation({ report = phase7, firstPass = false }: {
  report?:typeof phase7; firstPass?:boolean
}) {
  const title = firstPass ? 'Phase 7B confirmation evaluation' : 'Phase 7 challenge evaluation'
  const stages: [string,Stage][] = [['Supported discovery',report.supported],['Independent verification',report.verified]]
  return <section className="panel snapshot" aria-label={title}>
    <header className="panel-header bridge-heading"><div><h2>{title}</h2>
      <span className="period-label">{firstPass ? 'Independent synthetic seed · first-pass results' :
        'Frozen synthetic dataset · post-fix results'}</span></div><span className="status-pill">Offline scoring</span></header>
    <p>{report.population.genuine} genuine events · {report.population.benign} benign comparisons · {report.population.ambiguous} ambiguous cases assessed separately</p>
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Evaluation stages">
      <table className="data-table"><thead><tr><th scope="col">Stage</th><th scope="col">Precision</th>
        <th scope="col">Recall</th><th scope="col">Mean absolute error per genuine event</th></tr></thead>
        <tbody>{stages.map(([label,stage])=><tr key={label}><th scope="row">{label}</th><td>{pct(stage.precision)}</td>
          <td>{pct(stage.recall)}</td><td>USD {stage.financial_mae_usd_all_genuine}</td></tr>)}</tbody>
      </table>
    </div>
    <dl>
      <div><dt>Accepted findings with PostgreSQL traceability</dt><dd>{report.traceable_verified_findings} of {report.accepted_findings}</dd></div>
      <div><dt>Unsupported verified findings</dt><dd>{report.unsupported_verified_findings}</dd></div>
      <div><dt>Duplicate eligible economic keys</dt><dd>{report.duplicate_eligible_economic_keys}</dd></div>
      <div><dt>Portfolio aggregation difference</dt><dd>USD {report.portfolio_aggregation_error_usd}</dd></div>
      <div><dt>Median local portfolio retrieval</dt><dd>{report.performance.portfolio.median_ms.toFixed(1)} ms · {report.performance.portfolio.n} samples</dd></div>
      <div><dt>Median deterministic margin investigation</dt><dd>{(report.performance.investigation_margin.median_ms/1000).toFixed(2)} s · {report.performance.investigation_margin.n} samples</dd></div>
    </dl>
    <p>These results describe the labeled synthetic population.
      {!firstPass && ' Two expense amounts differed from the frozen expectations.'} Ground-truth cases remain in the offline evaluator.</p>
  </section>
}

export function SystemPage({ system, refresh }: { system:SystemState; refresh:()=>void }) {
  const overview = useOverview()
  const [cap, setCap] = useState<Capabilities>()
  const [analytics, setAnalytics] = useState<Analytics>()
  const [errors, setErrors] = useState<string[]>([])
  useEffect(() => {
    void requestInvestigation<Capabilities>('/capabilities').then(setCap,()=>setErrors(v=>[...v,'Execution capabilities could not be loaded.']))
    void fetch('/api/v1/analytics/capabilities').then(response=>{
      if (!response.ok) throw new Error()
      return response.json() as Promise<Analytics>
    }).then(setAnalytics,()=>setErrors(v=>[...v,'Analytical capabilities could not be loaded.']))
  },[])
  return <main className="content">
    <PageHeading title="System & Evaluation" description="Application readiness, analytical coverage, and validation evidence." />
    <Phase7Evaluation report={confirmation} firstPass />
    <Phase7Evaluation />
    <div className="executive-grid system-grid snapshot">
      <section className="panel" aria-label="System information">
        <header className="panel-header bridge-heading"><h2>Service readiness</h2><button onClick={refresh} disabled={system.status==='loading'}>Refresh connection</button></header>
        {system.status==='loading' && <Notice>Retrieving system information…</Notice>}
        {system.status==='offline' && <Notice kind="alert">Could not reach the application service. Refresh to retry.</Notice>}
        {system.status==='unavailable' && <Notice kind="alert">The application responded, but PostgreSQL readiness failed.</Notice>}
        {'info' in system && <dl>
          <div><dt>Application</dt><dd>{system.info.name}</dd></div><div><dt>Version</dt><dd>{system.info.version}</dd></div>
          <div><dt>Database</dt><dd>{system.status==='ready'?'Ready':'Unavailable'}</dd></div>
          <div><dt>Environment</dt><dd>{system.info.environment}</dd></div>
        </dl>}
      </section>
      <section className="panel" aria-label="Dataset">
        <header className="panel-header"><h2>Synthetic enterprise dataset</h2></header>
        {overview.status==='generated' ? <dl>
          <div><dt>Enterprise</dt><dd>{overview.enterprise_name}</dd></div>
          <div><dt>Reporting period</dt><dd>{formatPeriod(overview.full_period)}</dd></div>
          <div><dt>Fact records</dt><dd>{count.format(overview.fact_count)}</dd></div>
          <div><dt>Stores / vendors / products</dt><dd>{[overview.store_count,overview.vendor_count,overview.product_count].map(n=>count.format(n)).join(' / ')}</dd></div>
        </dl> : <Notice kind={overview.status==='error'?'alert':'status'}>{overview.status==='loading'?
          'Loading dataset dimensions…':overview.status==='error'?'Dataset information could not be loaded.':'The synthetic dataset has not been generated.'}</Notice>}
      </section>
      <section className="panel">
        <header className="panel-header"><h2>Execution and analytical coverage</h2></header>
        {errors.map(error=><Notice kind="alert" key={error}>{error}</Notice>)}
        <dl>
          <div><dt>Deterministic demo</dt><dd>Analytical tools run locally without external inference.</dd></div>
          <div><dt>Live AI</dt><dd>{cap ? cap.live_available ? 'Available when authorized' : cap.live_explanation : 'Checking availability…'}</dd></div>
          <div><dt>Configured model</dt><dd>{cap?.model ?? 'Unavailable'}</dd></div>
          <div><dt>MCP transport</dt><dd>Scoped analytical queries through a read-only PostgreSQL role.</dd></div>
        </dl>
        {analytics && <details className="fact-details"><summary>Analytical capabilities</summary><dl>
          {Object.entries(analytics).filter(([,values])=>Array.isArray(values)).map(([name,values])=>
            <div key={name}><dt>{name.replaceAll('_',' ')}</dt><dd>{values.map((v:string)=>v.replaceAll('_',' ')).join(' · ')}</dd></div>)}
        </dl></details>}
      </section>
      <section className="panel">
        <header className="panel-header"><h2>Historical validation</h2><span className="period-label">Earlier local validation reports</span></header>
        <p>Original demonstration dataset · 30 of 30 genuine events matched after verification. The evaluation also challenged 72 legitimate comparisons.</p>
        <p>Previously evaluated alternate dataset · 30 of 30 genuine events matched after verification. Benign-case scoring includes candidate selection.</p>
        <p>Phase 7 challenge before fixes · 27 of 30 genuine events verified, with two unsupported verified findings.</p>
        <p>The authorized Phase 5B flagship completed in 13.56 seconds with three model requests and three successful analytical calls. Read-only PostgreSQL checks matched all 30 source records cited by that run.</p>
        <p>These are historical observations on fictional data. Coverage and latency vary with the selected evidence and provider execution.</p>
      </section>
    </div>
    <section className="panel snapshot">
      <header className="panel-header"><h2>Financial controls and limitations</h2></header>
      <dl>
        <div><dt>Verification</dt><dd>Reconstructs scoped source evidence and classified amounts. Discovery and verification share deterministic arithmetic.</dd></div>
        <div><dt>Evaluation isolation</dt><dd>Ground truth is scored outside application runtime.</dd></div>
        <div><dt>Remediation</dt><dd>Local demonstration approval is required before simulation. Realized benefit remains unavailable.</dd></div>
      </dl>
    </section>
  </main>
}
