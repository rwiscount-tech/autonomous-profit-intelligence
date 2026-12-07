import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Notice, PageHeading, classificationLabel, money } from './design'

type Mode = 'deterministic_demo' | 'live_ai'
type Period = { start: string; end: string }
type TimelineEvent = { sequence: number; kind: string; data: Record<string, unknown>; timestamp: string }
type Run = { id: string; objective: string; mode: Mode; state: string; context: { period: Period }; created_at: string; report?: Report }
type Evidence = { entity: string; record_id: string; purpose: string; fields: Record<string, string> }
type Finding = {
  finding_id: string; subtype: string; root_cause: string; status: string
  supporting_evidence: Evidence[]; contradictory_evidence: Evidence[]
  exposure: { classification: string; amount: string }[]
}
type Report = {
  investigation_id?:string; status?:string; summary: string; observations: string[]; duration_ms: number; termination: string
  mode: Mode; financial_exposure: Record<string, string>; findings: Finding[]
  hypotheses: { id: string; question: string; status: string; missing?: string }[]
  limitations: string[]; unresolved: string[]; follow_up: string[]; assumptions: string[]
  usage: { tool_invocations: number; model_requests: number; input_tokens: number; output_tokens: number; estimated_cost?: string }
  calculations: Record<string, Record<string, string>>
}
type Capabilities = { live_available: boolean; live_explanation: string; objectives: Record<string, string> }
type Tool = { arguments?:Record<string,unknown>; result: { tool: string; error?: string; findings: Finding[]; calculations: Record<string, string>; limitations: string[] } }

const base = '/api/v1/investigations'
const text = (value: string) => value.replaceAll('_', ' ')
const label = { deterministic_demo: 'Deterministic Investigation Demo', live_ai: 'Live AI Investigation' }
const terminal = new Set(['completed', 'completed_with_limitations', 'budget_exhausted', 'cancelled', 'failed'])
const flagship = 'Margin Deterioration Investigation'
export const stageLabels: Record<string,string> = {
  created:'Objective accepted', planning:'Preparing the investigation', investigating:'Reviewing financial records',
  evaluating:'Evaluating evidence', synthesizing:'Preparing the report', completed:'Completed',
  completed_with_limitations:'Completed with limitations', budget_exhausted:'Execution limit reached',
  failed:'Investigation failed', cancelled:'Cancelled',
}
const executiveEvents: Record<string,string> = {
  objective_interpreted:'Objective scoped', tool_started:'Analytical operation started',
  tool_completed:'Analytical operation returned', evidence_collected:'Source evidence collected',
  evaluating:'Evidence evaluated', hypothesis_supported:'Hypothesis supported',
  hypothesis_rejected:'Hypothesis rejected', hypothesis_insufficient_evidence:'Evidence incomplete for hypothesis',
  limitation_identified:'Limitation identified', completed:'Report completed',
  completed_with_limitations:'Report completed with limitations',
}

export async function requestInvestigation<T>(path = '', body?: unknown): Promise<T> {
  const response = await fetch(base + path, body === undefined ? { cache: 'no-store' } : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(error?.error?.message ?? 'The investigation request failed.')
  }
  return response.json() as Promise<T>
}

function EvidenceItems({ title, items }: { title: string; items: Evidence[] }) {
  if (!items.length) return null
  return <section className="audit-evidence" aria-label={title}>
    <h3>{title}</h3>
    {items.map((item, index) => <div className="audit-source" key={`${item.entity}-${item.record_id}-${index}`}>
      <strong>{item.purpose}</strong><small>{text(item.entity)} · {item.record_id}</small>
      <dl>{Object.entries(item.fields).map(([field, value]) => <div key={field}><dt>{text(field)}</dt><dd>{value}</dd></div>)}</dl>
    </div>)}
  </section>
}

function FindingDetails({ finding, investigation }: { finding: Finding; investigation?:string }) {
  return <details className="audit-finding">
    <summary><strong>{text(finding.subtype)}</strong><small>{text(finding.status)} · {finding.supporting_evidence.length} supporting · {finding.contradictory_evidence.length} contradictory</small></summary>
    <div className="audit-detail">
      <p>{finding.root_cause}</p>
      {finding.exposure.map(item => <p key={item.classification}>{money(item.amount)} · {classificationLabel(item.classification)}</p>)}
      {investigation && finding.status==='supported_candidate' && <Link className="action secondary"
        to={`/opportunities?investigation=${investigation}&candidate=${finding.finding_id}`}>Verify this candidate →</Link>}
      <EvidenceItems title="Supporting evidence" items={finding.supporting_evidence} />
      <EvidenceItems title="Contradictory evidence" items={finding.contradictory_evidence} />
    </div>
  </details>
}

function Notes({ heading, items }: { heading: string; items: string[] }) {
  if (!items.length) return null
  return <details className="fact-details"><summary>{heading}</summary>
    {items.map((item, index) => <p key={index}>{item}</p>)}
  </details>
}

export function InvestigationReport({ report }: { report: Report }) {
  return <section className="panel" aria-label="Investigation report">
    <div className="panel-header bridge-heading"><h2>Investigation report</h2><span className="status-pill"
      data-state={report.status}>{stageLabels[report.status ?? 'completed'] ?? text(report.status ?? 'completed')}</span></div>
    <div className="report-summary"><h3>Executive summary</h3><p>{report.summary}</p></div>
    <div className="report-toolbar">{label[report.mode]} · {(report.duration_ms / 1000).toFixed(2)} s · {report.usage.tool_invocations} tool calls</div>
    {Object.entries(report.financial_exposure).length > 0 && <>
      <p>Candidate financial exposures · independent verification pending</p><dl>
      {Object.entries(report.financial_exposure).map(([classification, amount]) =>
        <div key={classification}><dt>{classificationLabel(classification)}</dt><dd>{money(amount)}</dd></div>)}
      </dl></>}
    <Notes heading="Material observations" items={report.observations} />
    <Notes heading="Hypotheses and outcomes" items={report.hypotheses.map(h => `${h.question} · ${text(h.status)}${h.missing ? ` · ${h.missing}` : ''}`)} />
    <Notes heading="Execution and usage details" items={[
      `${text(report.termination)} · ${report.usage.model_requests} model requests`,
      ...report.usage.model_requests > 0 ? [
        `${report.usage.input_tokens} input tokens · ${report.usage.output_tokens} output tokens`,
        report.usage.estimated_cost == null ? 'Estimated cost unavailable' : `Estimated inference cost USD ${report.usage.estimated_cost}`,
      ] : [],
    ]} />
    <Notes heading="Financial calculation references" items={Object.entries(report.calculations).flatMap(([id, values]) =>
      Object.entries(values).map(([metric, amount]) => `${text(metric)} · ${money(amount)} · ${id}`))} />
    {report.findings.map(finding => <FindingDetails key={finding.finding_id} finding={finding} investigation={report.investigation_id} />)}
    <Notes heading="Assumptions and limitations" items={[...report.assumptions, ...report.limitations]} />
    <Notes heading="Unresolved questions" items={report.unresolved} />
    <Notes heading="Recommended follow-up" items={report.follow_up} />
  </section>
}

export function Investigations() {
  const [params] = useSearchParams()
  const preset = params.get('preset') === 'margin' ? flagship : ''
  const [cap, setCap] = useState<Capabilities>()
  const [history, setHistory] = useState<Run[]>([])
  const [historyBusy,setHistoryBusy] = useState(true)
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<Run>()
  const [events, setEvents] = useState<TimelineEvent[]>([])
  const [details, setDetails] = useState<Tool>()
  const [objective, setObjective] = useState('')
  const [selectedPreset,setSelectedPreset] = useState(preset)
  const [mode, setMode] = useState<Mode>('deterministic_demo')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [now, setNow] = useState(Date.now())
  const activeId = selected?.id

  useEffect(() => {
    void requestInvestigation<Capabilities>('/capabilities').then(result => {
      setCap(result)
      if (preset && result.objectives[preset]) { setSelectedPreset(preset);setObjective(result.objectives[preset]) }
    }, e => setError(e.message))
  }, [preset])
  useEffect(() => {
    let active = true
    setHistoryBusy(true)
    void requestInvestigation<Run[]>(`?offset=${page * 20}&limit=20`).then(rows => {
      if (active) setHistory(rows)
    }, e => { if (active) setError(e.message) }).finally(()=>{if (active) setHistoryBusy(false)})
    return () => { active = false }
  }, [page, selected?.state])
  useEffect(() => {
    setEvents([])
    setDetails(undefined)
    if (!activeId) return
    const source = new EventSource(`${base}/${activeId}/events`)
    let listening = true
    source.onmessage = (event) => {
      const item: TimelineEvent = JSON.parse(event.data)
      setEvents(previous => previous.some(existing => existing.sequence === item.sequence) ? previous : [...previous, item])
    }
    source.addEventListener('end', () => {
      source.close()
      void requestInvestigation<Run>(`/${activeId}`).then(run => { if (listening) setSelected(run) },
        e => { if (listening) setError(e.message) })
    })
    const clock = setInterval(() => {if (listening && source.readyState !== EventSource.CLOSED) setNow(Date.now())}, 500)
    return () => { listening = false; clearInterval(clock); source.close() }
  }, [activeId])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const start = String(fields.get('start') ?? '')
    const end = String(fields.get('end') ?? '')
    if ((start || end) && (!start || !end || start >= end)) {
      setError('Provide both reporting dates in chronological order.')
      return
    }
    setError('')
    setBusy(true)
    try {
      const run = await requestInvestigation<Run>('', { objective, mode, scope: start ? { period: { start, end } } : {} })
      setSelected(run)
      setNow(Date.now())
    } catch (e) { setError(e instanceof Error ? e.message : 'Investigation could not start.') }
    finally { setBusy(false) }
  }

  const running = selected && !terminal.has(selected.state)
  const current = [...events].reverse().find(item =>
    ['planning', 'investigating', 'evaluating', 'synthesizing', ...terminal].includes(item.kind),
  )?.kind ?? selected?.state

  return <main className="content">
    <PageHeading title="Investigations" description="Ask a focused business question and follow the analysis to its supporting financial records." />
    <div className="audit-results">
      <section className="panel" aria-label="Start investigation">
        <div className="panel-header"><h2>Executive objective</h2></div>
        <form className="audit-controls audit-form investigation-form" onSubmit={submit}>
          <label>Preset<select value={cap?.objectives[selectedPreset] ? selectedPreset : ''} onChange={e => {setSelectedPreset(e.target.value);setObjective(cap?.objectives[e.target.value] ?? '')}}>
            <option value="">Select an objective</option>
            {Object.keys(cap?.objectives ?? {}).map(key => <option key={key}>{key}</option>)}
          </select></label>
          <label className="investigation-objective">Objective<textarea minLength={12} maxLength={1500} required value={objective} onChange={e => {setSelectedPreset('');setObjective(e.target.value)}} /></label>
          <label>Execution mode<select value={mode} onChange={e => setMode(e.target.value as Mode)}>
            <option value="deterministic_demo">{label.deterministic_demo}</option>
            <option value="live_ai" disabled={!cap?.live_available}>{label.live_ai}</option>
          </select></label>
          <label>Start date<input type="date" name="start" /></label>
          <label>End date (exclusive)<input type="date" name="end" /></label>
          <button disabled={busy} type="submit">Start investigation</button>
        </form>
        <p>Deterministic Investigation Demo runs the analytical tools using a preset selection policy. Live AI Investigation uses the configured language model to select tools and evaluate evidence.</p>
        {cap ? !cap.live_available && <Notice>{cap.live_explanation}</Notice> : !error && <Notice>Checking investigation modes…</Notice>}
      </section>
      {error && <p role="alert">{error}</p>}
      {selected && <section className="panel report-stage" aria-label="Investigation timeline">
        <div className="panel-header"><h2>Investigation timeline</h2></div>
        <p>{selected.objective}</p>
        <p role="status"><span className="status-pill" data-state={current}>{stageLabels[current ?? 'created'] ?? text(current ?? 'created')}</span> · {label[selected.mode]}{running && ` · ${Math.max(0, (now - Date.parse(selected.created_at)) / 1000).toFixed(1)} s elapsed`}</p>
        {running && <button className="investigation-action" onClick={() => void requestInvestigation(`/${selected.id}/cancel`, {}).catch(e => setError(e.message))}>Cancel investigation</button>}
        <ol className="timeline">{events.filter(event=>event.kind in executiveEvents).map(event => <li key={event.sequence}>
          <strong>{executiveEvents[event.kind]}</strong>
          {['tool', 'question', 'error', 'detail'].map(key =>
            typeof event.data[key] === 'string' ? <span key={key}> · {text(String(event.data[key]))}</span> : null)}
          {event.kind === 'tool_completed' && <button onClick={() => void requestInvestigation<Tool>(`/${selected.id}/tools/${event.data.id}`).then(setDetails, e => setError(e.message))}>Inspect tool result</button>}
        </li>)}</ol>
        {!events.length && <Notice>Waiting for the persisted activity stream…</Notice>}
        {events.length > 0 && <details className="fact-details"><summary>Persisted activity details ({events.length})</summary>
          <ol className="timeline">{events.map(event=><li key={event.sequence}><time dateTime={event.timestamp}>
            {new Date(event.timestamp).toLocaleTimeString()}</time> · {text(event.kind)}</li>)}</ol>
        </details>}
        {details && <section className="audit-detail" aria-label="Tool result">
          <h3>{text(details.result.tool)}</h3>
          {details.result.error && <p>{details.result.error}</p>}
          {Object.entries(details.result.calculations).map(([name, value]) => <p key={name}>{text(name)} · {money(value)}</p>)}
          {details.result.findings.map(finding => <FindingDetails key={finding.finding_id} finding={finding} />)}
          {details.result.limitations.map(value => <p key={value}>{value}</p>)}
          <details className="fact-details"><summary>MCP arguments and response</summary>
            <pre className="technical-json">{JSON.stringify(details,null,2)}</pre>
          </details>
        </section>}
      </section>}
      {selected?.report && <InvestigationReport report={selected.report} />}
      <section className="panel" aria-label="Investigation history">
        <div className="panel-header"><h2>Investigation history</h2></div>
        {historyBusy ? <Notice>Loading investigation history…</Notice> : !history.length && <p>No investigations on this page.</p>}
        <ul className="timeline">{history.map(run => <li key={run.id}>
          <button onClick={() => void requestInvestigation<Run>(`/${run.id}`).then(setSelected, e => setError(e.message))}>Open investigation</button>
          <strong>{run.objective}</strong><span>{label[run.mode]} · {text(run.state)} · {run.context.period.start} to {run.context.period.end}</span>
        </li>)}</ul>
        <div className="panel-header"><button disabled={!page} onClick={() => setPage(page - 1)}>Previous</button>{' '}
          <button disabled={history.length < 20} onClick={() => setPage(page + 1)}>Next</button></div>
      </section>
    </div>
  </main>
}
