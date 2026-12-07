import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Metric, Notice, PageHeading, classificationLabel, money } from './design'

type Category = 'expense' | 'procurement' | 'margin'
type Status = 'supported_candidate' | 'legitimate_activity' | 'insufficient_evidence' | 'anomaly_detected'
interface Period { start: string; end: string }
interface Evidence {
  entity: string
  record_id: string
  purpose: string
  fields: Record<string, string>
}
interface Finding {
  finding_id: string
  category: Category
  subtype: string
  status: Status
  root_cause: string
  methodology: string
  period: Period
  evidence_completeness: string
  supporting_evidence: Evidence[]
  contradictory_evidence: Evidence[]
  assumptions: { description: string }[]
  unresolved_questions: string[]
  exposure: { classification: string; amount: string; lower_bound: string; upper_bound: string }[]
}
interface BaselineResult {
  dataset_fingerprint?:string
  execution_id: string
  reporting_period: Period
  duration_ms: number
  anomaly_count: number
  candidate_count: number
  legitimate_count: number
  insufficient_count: number
  findings: Finding[]
  limitations: { code: string; detail: string }[]
}

const statuses: Record<Status, string> = {
  supported_candidate: 'Supported candidate',
  legitimate_activity: 'Legitimate activity',
  insufficient_evidence: 'Insufficient evidence',
  anomaly_detected: 'Anomaly detected',
}

const label = (value: string) => value.replaceAll('_', ' ')

export async function runAnalytics(signal: AbortSignal, period?: Period): Promise<BaselineResult> {
  const response = await fetch('/api/v1/analytics/baseline/run', {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(period ? { scope: { period } } : {}),
  })
  if (response.status === 409) throw new Error('Generate an enterprise dataset and apply the analytics migration first.')
  if (response.status === 422) throw new Error('The reporting period must fall within the active dataset.')
  if (!response.ok) throw new Error('The baseline could not run. Try again or choose a shorter reporting period.')
  return response.json() as Promise<BaselineResult>
}

function EvidenceList({ title, entries }: { title: string; entries: Evidence[] }) {
  if (!entries.length) return null
  return (
    <div className="audit-evidence">
      <h3>{title}</h3>
      {entries.map((entry, index) => (
        <div className="audit-source" key={`${entry.entity}-${entry.record_id}-${index}`}>
          <strong>{entry.purpose}</strong>
          <small>{label(entry.entity)} · {entry.record_id}</small>
          <dl>{Object.entries(entry.fields).map(([key, value]) => (
            <div key={key}><dt>{label(key)}</dt><dd>{value}</dd></div>
          ))}</dl>
        </div>
      ))}
    </div>
  )
}

export function AuditResults({ result, onVerify }: { result: BaselineResult; onVerify?:(finding:Finding)=>void }) {
  const [status, setStatus] = useState<Status | 'all'>('all')
  const [category, setCategory] = useState<Category | 'all'>('all')
  const [financial, setFinancial] = useState('all')
  const [minimum, setMinimum] = useState('')
  const financialClasses = [...new Set(result.findings.flatMap(item=>item.exposure.map(e=>e.classification)))]
  const list = result.findings.filter((item) =>
    (status === 'all' || item.status === status) && (category === 'all' || item.category === category) &&
    ((financial === 'all' && !minimum) || item.exposure.some(entry=>
      (financial === 'all' || entry.classification === financial) && (!minimum || Number(entry.amount)>=Number(minimum)))),
  )
  return (
    <div className="audit-results">
      <section className="panel" aria-label="Execution results">
        <div className="panel-header">
          <h2>Execution complete</h2>
          <div className="period-label">Reporting period {result.reporting_period.start} to {result.reporting_period.end} (exclusive) · {(result.duration_ms / 1000).toFixed(2)} s</div>
        </div>
        <dl className="metrics-grid audit-metrics">
          <Metric label="Anomaly signals" value={result.anomaly_count}/>
          <Metric label="Supported candidates" value={result.candidate_count}/>
          <Metric label="Legitimate activity" value={result.legitimate_count}/>
          <Metric label="Insufficient evidence" value={result.insufficient_count}/>
        </dl><p>Domains reviewed · Expense, procurement, and margin</p>
      </section>
      <section className="panel" aria-label="Analytical findings">
        <div className="panel-header">
          <h2>Analytical findings</h2>
          <div className="audit-controls">
            <label>Finding status
              <select value={status} onChange={(event) => setStatus(event.target.value as Status | 'all')}>
                <option value="all">All finding statuses</option>
                {Object.entries(statuses).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
              </select>
            </label>
            <label>Business domain
              <select value={category} onChange={(event) => setCategory(event.target.value as Category | 'all')}>
                <option value="all">All categories</option>
                {['expense', 'procurement', 'margin'].map((value) => <option key={value}>{value}</option>)}
              </select>
            </label>
            <label>Financial classification<select value={financial} onChange={e=>setFinancial(e.target.value)}>
              <option value="all">All financial classifications</option>
              {financialClasses.map(key=><option value={key} key={key}>{classificationLabel(key)}</option>)}
            </select></label>
            <label>Minimum exposure (USD)<input type="number" value={minimum} min="0" step=".01" onChange={e=>setMinimum(e.target.value)} /></label>
          </div>
        </div>
        {!list.length && <p>No findings match these filters.</p>}
        {list.map((item) => (
          <details className="audit-finding" key={item.finding_id}>
            <summary>
              <strong>{label(item.subtype)}</strong>
              <small>{label(item.category)} · {statuses[item.status]} · {item.supporting_evidence.length + item.contradictory_evidence.length} evidence references</small>
              {item.exposure.map((entry) => (
                <span key={entry.classification}>{money(entry.amount)} · {classificationLabel(entry.classification)}</span>
              ))}
            </summary>
            <div className="audit-detail">
              <p>{item.root_cause}</p>
              <p>{item.methodology}</p>
              <p>Evidence assessment: {label(item.evidence_completeness)}</p>
              {item.exposure.filter((entry) => entry.lower_bound !== entry.upper_bound).map((entry) => (
                <p key={entry.classification}>Attribution range for {classificationLabel(entry.classification)}: {money(entry.lower_bound)} to {money(entry.upper_bound)}</p>
              ))}
              {item.assumptions.map((entry) => <p key={entry.description}>{entry.description}</p>)}
              {item.unresolved_questions.map((entry) => <p key={entry}>{entry}</p>)}
              {onVerify && item.status==='supported_candidate' && <button onClick={()=>onVerify(item)}>Open candidate for verification</button>}
              <EvidenceList title="Supporting evidence" entries={item.supporting_evidence} />
              <EvidenceList title="Contradictory evidence" entries={item.contradictory_evidence} />
            </div>
          </details>
        ))}
      </section>
      <details className="panel fact-details">
        <summary>Analytical limitations</summary>
        {result.limitations.map((entry) => <p key={entry.detail}>{entry.detail}</p>)}
      </details>
    </div>
  )
}

export function EnterpriseAudit() {
  const navigate = useNavigate()
  const [result, setResult] = useState<BaselineResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const active = useRef<AbortController | null>(null)
  useEffect(() => () => active.current?.abort(), [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const start = String(fields.get('start') ?? '')
    const end = String(fields.get('end') ?? '')
    if ((start || end) && (!start || !end || start >= end)) {
      setError('Enter both dates in chronological order, or leave both blank for the full dataset.')
      return
    }
    const controller = new AbortController()
    active.current?.abort()
    active.current = controller
    setBusy(true)
    setError('')
    setResult(null)
    try {
      const response = await runAnalytics(AbortSignal.any([controller.signal, AbortSignal.timeout(45000)]),
        start && end ? { start, end } : undefined)
      if (!controller.signal.aborted) setResult(response)
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : 'The baseline could not run.')
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return (
    <main className="content" aria-busy={busy}>
      <PageHeading title="Enterprise Audit" description="Screen recorded transactions and compare candidate signals with legitimate activity."
        action={<Link className="action secondary" to="/investigations">Open investigations →</Link>} />
      <div className="audit-results">
        <section className="panel" aria-label="Run analysis">
          <div className="panel-header"><h2>Reporting scope</h2></div>
          <form className="audit-controls audit-form" onSubmit={submit}>
            <label>Start date<input type="date" name="start" /></label>
            <label>End date (exclusive)<input type="date" name="end" /></label>
            <button type="submit" disabled={busy}>Run baseline</button>
          </form>
          <p>Leave both dates blank to analyze the full dataset. Supported candidates are pending independent verification.</p>
        </section>
        {busy && <Notice>Running the deterministic financial review…</Notice>}
        {error && <p role="alert">{error}</p>}
      </div>
      {result && <AuditResults key={result.execution_id} result={result}
        onVerify={result.dataset_fingerprint ? finding=>navigate('/opportunities', {state:{
          baseline:{dataset_fingerprint:result.dataset_fingerprint, findings:[finding], reporting_period:result.reporting_period},
          candidate:finding.finding_id,
        }}) : undefined} />}
    </main>
  )
}
