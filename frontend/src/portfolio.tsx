import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { Notice, PageHeading, classificationLabel, money } from './design'

type Evidence = { entity: string; record_id: string; fields: Record<string,string> }
type Finding = { finding_id: string; status: string; subtype: string; category: string; exposure?: Exposure[]; supporting_evidence: Evidence[]; contradictory_evidence: Evidence[] }
type Verification = { id: string; opportunity_id?: string; candidate_id: string; investigation_id?: string; original: Finding; recalculated?: Finding; outcome: string; reason: string; discrepancies: Record<string,string>; limitations: string[]; method?:string }
type Exposure = { classification: string; amount: string; lower_bound: string; upper_bound: string }
type Opportunity = { id: string; title: string; state: string; owner: string; category: string; exposures: Exposure[]; exposure_ids: string[]; relationships: string[]; verification_outcome: string; priority: number; assumptions: string[] }
type Portfolio = { totals: Record<string,string>; outcomes: Record<string,number>; unique_exposures: number; excluded_overlap: number; items: Opportunity[] }
type Estimate = { classification:string; amount:string; assumptions?: {description:string}[] }
type ScenarioResult = { scenario?: Scenario; estimates: Estimate[]; roi_pct: string | null; payback_months: number | null }
type HistoricalScenario = { name: string; recovery_rate: string; future_realization_rate: string; implementation_cost: string; annual_operating_cost: string; delay_months: number; recovery_month: number }
type Horizon = {name:string; implementation_cost:string; additional_costs:string; horizon_months:number}
type Scenario = HistoricalScenario
  | (Horizon & {kind:'payment_prevention'; preventable_rate:string; acknowledge_contingent_eligibility:true})
  | (Horizon & {kind:'promotion_improvement'; eliminable_rate:string; demand_contribution_loss:string; acknowledge_fixed_volume_basis:true})
type Run = { id: string; objective: string; state: string; report?: { findings: Finding[] } }
type Baseline = { dataset_fingerprint: string; findings: Finding[]; reporting_period?:{ start:string; end:string } }
type Proposal = { id: string; opportunity_id: string; version: number; state: string; action: string; owner: string; modeled_outcome: ScenarioResult | null; realized_explanation: string; justification?:string; risks?:string[]; requirements?:string[]; expected_outcome?:string }
type ProposalDetail = { proposal: Proposal; history: {id:string; actor:string; previous_state:string; new_state:string; version:number; reason:string}[]; simulations: {id:string; status:string; simulated_financial_outcome:ScenarioResult|null; realized_explanation:string}[] }

const label = (value:string) => value.replaceAll('_',' ')
const classes = ['observed_historical_loss','preventable_outstanding_payment','observed_policy_variance'] as const

export async function portfolioRequest<T>(path:string, body?:unknown): Promise<T> {
  const response = await fetch('/api/v1'+path, body === undefined ? {cache:'no-store'} : {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body),
  })
  if (!response.ok) throw new Error(response.status===409 ? 'The requested action conflicts with the current state or version.' :
    response.status===422 ? 'Check the requested scope or financial assumptions and try again.' : `Request failed (HTTP ${response.status}).`)
  return response.json() as Promise<T>
}

function Figures({ values }: { values: Record<string,string> }) {
  return <dl>{Object.entries(values).map(([kind,amount]) => <div key={kind}><dt>{classificationLabel(kind)}</dt><dd className={Number(amount)<0 ? 'adverse-text' : undefined}>{money(amount)}</dd></div>)}</dl>
}

function EvidenceList({ title, values }: { title:string; values:Evidence[] }) {
  return <details className="audit-finding"><summary>{title} ({values.length})</summary>
    <div className="audit-detail">{values.map((item,index)=><details key={item.record_id+index}>
      <summary>{label(item.entity)} · {item.record_id}</summary>
      <dl>{Object.entries(item.fields).map(([key,val])=><div key={key}><dt>{label(key)}</dt><dd>{val}</dd></div>)}</dl>
    </details>)}</div>
  </details>
}

export function VerificationEvidence({ value }: {value:Verification}) {
  return <details className="audit-finding"><summary>{label(value.outcome)} · {label(value.original.subtype)}</summary>
    <div className="audit-detail"><p>{value.reason}</p>
    {value.method && <p>{value.method}</p>}
    <details className="fact-details"><summary>Candidate and investigation identifiers</summary>
      <p>Candidate {value.candidate_id}{value.investigation_id && ` · Investigation ${value.investigation_id}`}</p>
    </details>
    <h4>Original candidate</h4><Figures values={Object.fromEntries((value.original.exposure??[]).map(e=>[e.classification,e.amount]))} />
    <EvidenceList title="Original supporting records" values={value.original.supporting_evidence} />
    <h4>Recalculated minus original</h4><Figures values={value.discrepancies} />
    {value.recalculated && <>
      <h4>Independently recalculated</h4><Figures values={Object.fromEntries((value.recalculated.exposure??[]).map(e=>[e.classification,e.amount]))} />
      <EvidenceList title="Verified supporting records" values={value.recalculated.supporting_evidence} />
      <EvidenceList title="Contradictory records and adjustments" values={value.recalculated.contradictory_evidence} />
    </>}
    {value.limitations.map(item=><p key={item}>{item}</p>)}
    </div>
  </details>
}

export function Estimates({ result }: {result:ScenarioResult}) {
  const scenario = result.scenario
  return <><Figures values={Object.fromEntries(result.estimates.map(x=>[x.classification,x.amount]))} />
  {scenario && !('kind' in scenario) && <p>Assumed recovery {Number(scenario.recovery_rate)*100}% · recovery month {scenario.recovery_month} · implementation delay {scenario.delay_months} months</p>}
  {scenario && 'kind' in scenario && <>
    <p>{scenario.horizon_months}-month scenario · {scenario.kind==='payment_prevention'
      ? `Assumed preventable proportion ${Number(scenario.preventable_rate)*100}%`
      : `Assumed eliminable proportion ${Number(scenario.eliminable_rate)*100}%`}</p>
    {result.estimates[0]?.assumptions?.map(a=><p key={a.description}>{a.description}</p>)}
  </>}
  <p>Estimated ROI {result.roi_pct === null ? 'unavailable' : `${result.roi_pct}%`} · Payback {result.payback_months===null ? 'unavailable' : `${result.payback_months} months`}</p></>
}

const scenarioKinds = {
  observed_historical_loss:'historical_recovery',
  preventable_outstanding_payment:'payment_prevention',
  observed_policy_variance:'promotion_improvement',
} as const
type ScenarioKind = typeof scenarioKinds[keyof typeof scenarioKinds]
const scenarioTitles = {
  historical_recovery:'Historical recovery',
  payment_prevention:'Outstanding payment prevention',
  promotion_improvement:'Promotional contribution improvement',
}

export function CandidateCounts({ outcomes }: {outcomes:Portfolio['outcomes']}) {
  return <div aria-label="Candidate verification counts">
    <p role="status">{outcomes.pending_verification ?? 0} persisted candidates awaiting verification</p>
    <dl>{Object.entries(outcomes).filter(([kind])=>kind!=='pending_verification').map(([kind,count])=>
      <div key={kind}><dt>{label(kind)}</dt><dd>{count}</dd></div>)}</dl>
  </div>
}

export function ScenarioFields({ kind }: {kind:ScenarioKind}) {
  if (kind==='historical_recovery') return <>
    <label>Recovery proportion<input name="rate" type="number" min="0" max="1" step="0.01" required /></label>
    <label>Annual operating cost (USD)<input name="operating" type="number" min="0" step="0.01" required /></label>
    <label>Delay months<input name="delay" type="number" min="0" max="120" required /></label>
    <label>Recovery month<input name="recovery" type="number" min="1" max="120" required /></label>
  </>
  return <>
    <label>{kind==='payment_prevention' ? 'Preventable proportion' : 'Eliminable proportion'}
      <input name="rate" type="number" min="0" max="1" step="0.01" required /></label>
    {kind==='promotion_improvement' && <label>Assumed demand contribution loss (USD)
      <input name="demand" type="number" min="0" step="0.01" required /></label>}
    <label>Additional costs over the horizon (USD)<input name="additional" type="number" min="0" step="0.01" required /></label>
    <label>Reporting horizon (months)<input name="horizon" type="number" min="1" max="120" required /></label>
    <label><input type="checkbox" name="acknowledge" required />{kind==='payment_prevention'
      ? 'I assume the modeled proportion can legally and operationally be prevented within the horizon.'
      : 'Gross improvement assumes fixed volume and unchanged economics. Demand loss is entered separately at corrected policy economics.'}</label>
  </>
}

export function Opportunities() {
  const [params,setParams] = useSearchParams()
  const auditContext = useLocation().state as {baseline?:Baseline; candidate?:string} | null
  const requestedRun = params.get('investigation')
  const requestedCandidate = params.get('candidate')
  const requestedOpportunity = params.get('opportunity')
  const detailHeading = useRef<HTMLElement>(null)
  const [portfolio,setPortfolio] = useState<Portfolio>()
  const [filters,setFilters] = useState<Record<string,string>>({})
  const [page,setPage] = useState(0)
  const [history,setHistory] = useState<Run[]>([])
  const [run,setRun] = useState<Run>()
  const [baseline,setBaseline] = useState<Baseline|undefined>(auditContext?.baseline)
  const [candidate,setCandidate] = useState(auditContext?.candidate ?? '')
  const [verification,setVerification] = useState<Verification>()
  const [selected,setSelected] = useState<{opportunity:Opportunity; verifications:Verification[]}>()
  const [scenarioKind,setScenarioKind] = useState<ScenarioKind>()
  const [scenario,setScenario] = useState<{input:Scenario;result:ScenarioResult}>()
  const [draft,setDraft] = useState<Proposal>()
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const [reload,setReload] = useState(0)
  const [portfolioBusy,setPortfolioBusy] = useState(true)
  const reportFindings = run?.report?.findings ?? baseline?.findings ?? []
  const supported = reportFindings.filter(f=>f.status==='supported_candidate')
  const kinds = classes.flatMap(classification=>selected?.opportunity.exposures.some(
    entry=>entry.classification===classification&&Number(entry.amount)>0 &&
      (classification!=='observed_policy_variance' || selected.opportunity.exposure_ids.every(key=>key.startsWith('sale:'))))
      ? [scenarioKinds[classification]] : [])
  const kind = scenarioKind ?? kinds[0]

  useEffect(()=>{
    const query = new URLSearchParams({limit:'20',offset:String(20*page)})
    for (const [key,value] of Object.entries(filters)) if (value) query.set(key,value)
    let active = true
    setPortfolioBusy(true)
    void portfolioRequest<Portfolio>(`/opportunities?${query}`).then(value=>{if (active) setPortfolio(value)},
      e=>{if (active) setError(e.message)}).finally(()=>{if (active) setPortfolioBusy(false)})
    return ()=>{active=false}
  },[filters,page,reload])
  useEffect(()=>{
    void portfolioRequest<Run[]>('/investigations?limit=30').then(setHistory,e=>setError(e.message))
  },[])

  useEffect(()=>{
    if (!requestedRun) return
    let active = true
    void portfolioRequest<Run>(`/investigations/${requestedRun}`).then(item=>{
      if (!active) return
      setRun(item)
      setCandidate(requestedCandidate ?? '')
    },e=>{if (active) setError(e.message)})
    return ()=>{active=false}
  },[requestedRun,requestedCandidate])

  useEffect(()=>{
    if (!requestedOpportunity) return
    let active = true
    setScenario(undefined);setScenarioKind(undefined);setDraft(undefined);setSelected(undefined)
    void portfolioRequest<{opportunity:Opportunity;verifications:Verification[]}>(`/opportunities/${requestedOpportunity}`)
      .then(value=>{if (active) setSelected(value)},e=>{if (active) setError(e.message)})
    return ()=>{active=false}
  },[requestedOpportunity])
  useEffect(()=>{ if (selected) detailHeading.current?.focus() },[selected])

  async function perform(task:()=>Promise<void>) {
    setBusy(true); setError('')
    try { await task() } catch(e) { setError(e instanceof Error ? e.message : 'The request failed.') } finally { setBusy(false) }
  }

  function inspect(id:string) {
    setParams(previous=>{const next = new URLSearchParams(previous);next.set('opportunity',id);return next})
  }
  function verify() {
    return perform(async()=>{
      const finding = supported.find(f=>f.finding_id===candidate)
      if (!finding) return
      const body = run ? {investigation_id:run.id,candidate_id:candidate} : {baseline:finding,fingerprint:baseline?.dataset_fingerprint,baseline_period:baseline?.reporting_period}
      setVerification(await portfolioRequest('/verifications',body))
      setReload(v=>v+1)
    })
  }
  function model(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const name = String(data.get('name'))
    const implementation_cost = String(data.get('implementation'))
    const rate = String(data.get('rate'))
    const horizon = {name, implementation_cost, additional_costs:String(data.get('additional')),
      horizon_months:Number(data.get('horizon'))}
    let input:Scenario
    if (kind==='payment_prevention') {
      input = {...horizon, kind, preventable_rate:rate, acknowledge_contingent_eligibility:true}
    } else if (kind==='promotion_improvement') {
      input = {...horizon, kind, eliminable_rate:rate, demand_contribution_loss:String(data.get('demand')),
        acknowledge_fixed_volume_basis:true}
    } else {
      input = {name, implementation_cost, recovery_rate:rate, future_realization_rate:'0',
        annual_operating_cost:String(data.get('operating')), delay_months:Number(data.get('delay')),
        recovery_month:Number(data.get('recovery'))}
    }
    return perform(async()=>setScenario({input,result:await portfolioRequest(`/opportunities/${selected?.opportunity.id}/scenario`,input)}))
  }
  const pick = (key:string,value:string) => {setFilters(old=>({...old,[key]:value}));setPage(0)}

  const detail = selected && <section ref={detailHeading} tabIndex={-1} className="panel" aria-label="Opportunity details">
      <div className="panel-header bridge-heading"><h2>{selected.opportunity.title}</h2>
        <span className="status-pill" data-state={selected.opportunity.state}>{label(selected.opportunity.state)}</span></div>
      <p>{selected.opportunity.owner} · {label(selected.opportunity.verification_outcome)} · Priority {selected.opportunity.priority}</p>
      <Figures values={Object.fromEntries(selected.opportunity.exposures.map(e=>[e.classification,e.amount]))} />
      <p className="report-summary">{selected.opportunity.category==='expense' ? 'Review the invoices and settlement records before deciding whether to reconcile or pursue recovery.' :
        selected.opportunity.category==='procurement' ? 'Confirm billed rates, contract terms, and applicable credits before disputing a payment.' :
        'Review the relevant policy and booked contribution costs before modeling a corrective action.'}</p>
      <details className="audit-finding"><summary>Economic identities and provenance</summary>
        <p>{selected.opportunity.exposure_ids.join(', ')}</p>
        {selected.opportunity.relationships.length>0 && <p>Related overlapping exposures {selected.opportunity.relationships.join(', ')}</p>}
        {selected.opportunity.assumptions.map(a=><p key={a}>{a}</p>)}
      </details>
      {selected.verifications.map(v=><VerificationEvidence key={v.id} value={v} />)}
      {selected.opportunity.state==='eligible' && kind &&
        <form className="scenario-panel" aria-label="Financial scenario" onSubmit={model}
          onChange={()=>setScenario(undefined)}>
          <h3>Model a corrective action</h3><p className="period-label">Enter assumptions for a conditional projection.</p>
          <fieldset className="audit-controls scenario-fields" disabled={busy}>
            {kinds.length>1 ? <label>Financial model<select value={kind} onChange={e=>setScenarioKind(e.target.value as ScenarioKind)}>
              {kinds.map(value=><option key={value} value={value}>{scenarioTitles[value]}</option>)}
            </select></label> : <legend>{scenarioTitles[kind]}</legend>}
            <label>Scenario<select name="name"><option>base</option><option>conservative</option><option>optimistic</option></select></label>
            <label>Implementation cost (USD)<input name="implementation" type="number" min="0" step="0.01" required /></label>
            <ScenarioFields key={kind} kind={kind} />
            <button disabled={busy}>Calculate scenario</button>
          </fieldset>
        </form>}
      {scenario && <section aria-label="Conditional scenario results"><p>Illustrative scenario with explicit assumptions</p><Estimates result={scenario.result} /></section>}
      {selected.opportunity.state==='eligible' && <div className="form-actions"><button className="action primary" disabled={busy} onClick={()=>void perform(async()=>{
        setDraft(await portfolioRequest('/remediations',{opportunity_id:selected.opportunity.id,scenario:scenario?.input??null}))
      })}>Create remediation proposal</button></div>}
      {draft && <p role="status">Proposal created. <Link className="investigation-link" to={`/remediations?id=${draft.id}`}>Open remediation proposal</Link></p>}
    </section>

  return <main className="content"><PageHeading title="Opportunity Portfolio" description="Prioritize verified exposures and model corrective actions using explicit assumptions." /><div className="audit-results">
    {error && <Notice kind="alert">{error} <button onClick={()=>{setError('');setReload(v=>v+1)}}>Refresh portfolio</button></Notice>}
    {detail}
    {requestedOpportunity && !selected && !error && <Notice>Loading opportunity details…</Notice>}
    <section className="panel" aria-label="Candidate verification"><div className="panel-header"><h2>Verify a candidate</h2></div>
      <div className="audit-controls audit-form">
      <label>Investigation<select aria-label="Investigation" value={run?.id ?? ''} onChange={e=>{
        const id=e.target.value;setCandidate('');setRun(undefined);setBaseline(undefined)
        if (id) void perform(async()=>setRun(await portfolioRequest(`/investigations/${id}`)))
      }}><option value="">Choose an investigation</option>{history.filter(i=>!['created','planning','investigating'].includes(i.state)).map(i=>
        <option key={i.id} value={i.id}>{i.objective.slice(0,70)} · {i.id.slice(0,8)}</option>)}</select></label>
      <button disabled={busy} onClick={()=>void perform(async()=>{setRun(undefined);setCandidate('');setBaseline(await portfolioRequest('/analytics/baseline/run',{}))})}>Load baseline candidates</button>
      <label>Candidate<select aria-label="Candidate" value={candidate} onChange={e=>setCandidate(e.target.value)}><option value="">Choose a candidate</option>
        {supported.map(f=><option key={f.finding_id} value={f.finding_id}>{label(f.category)} · {label(f.subtype)} · {f.finding_id.slice(0,8)}</option>)}
      </select></label>
      <button disabled={busy||!candidate} onClick={()=>void verify()}>Verify candidate</button></div>
      <p>{candidate ? 'The selected candidate is ready for independent source reconstruction.' :
        'Select a completed investigation or load baseline candidates to start independent verification.'}</p>
      {verification && <><p role="status">{label(verification.outcome)} · {verification.reason}</p><VerificationEvidence value={verification} />
        {verification.opportunity_id && <button className="investigation-action" onClick={()=>void inspect(verification.opportunity_id!)}>Inspect verified opportunity</button>}</>}
    </section>
    {portfolioBusy && !portfolio && <Notice>Loading the verified portfolio…</Notice>}
    {portfolio && <section className="panel" aria-label="Verified exposures"><div className="panel-header"><h2>Verified exposure by classification</h2></div>
      <Figures values={portfolio.totals} />
      <p>{portfolio.unique_exposures} eligible unique exposures · {portfolio.excluded_overlap} held for overlap review</p>
      <details className="fact-details" open><summary>Candidate verification status</summary><CandidateCounts outcomes={portfolio.outcomes} /></details>
      <div className="audit-controls audit-form">
      {Object.entries({category:['expense','procurement','margin'], classification:classes,state:['eligible','overlap_review'],
        priority:['1','2','3'],outcome:['verified','verified_with_limitations'],owner:['Accounts payable','Procurement','Commercial operations'],
        sort:['priority','amount']}).map(([name,values])=><label key={name}>{label(name)}
        <select value={filters[name]??''} onChange={e=>pick(name,e.target.value)}><option value="">Any</option>
          {values.map(v=><option key={v} value={v}>{classificationLabel(v)}</option>)}</select></label>)}
        <label>Minimum exposure (USD)<input type="number" min="0" step=".01" value={filters.minimum??''} onChange={e=>pick('minimum',e.target.value)} /></label>
      </div>
      {!portfolio.items.length && <p>{portfolio.unique_exposures ? 'No opportunities match these filters.' :
        'There are no eligible verified exposures for this dataset. Verify a supported candidate to populate the portfolio.'}</p>}
      {portfolio.items.length>0 && <div className="table-scroll" tabIndex={0} role="region" aria-label="Prioritized opportunity table">
        <table className="data-table"><thead><tr>
          <th scope="col">Opportunity</th><th scope="col">Verified exposure</th><th scope="col">Owner</th>
          <th scope="col">Priority</th><th scope="col">Status</th>
        </tr></thead><tbody>{portfolio.items.map(item=><tr key={item.id}>
          <td><button className="investigation-link table-link" onClick={()=>inspect(item.id)}>{item.title}</button>
            <small>{label(item.category)} · {label(item.verification_outcome)}</small></td>
          <td className="financial">{item.exposures.map(e=><div key={e.classification}>{money(e.amount)}<small>{classificationLabel(e.classification)}</small></div>)}</td>
          <td>{item.owner}</td><td>{item.priority}</td><td><span className="status-pill">{label(item.state)}</span></td>
        </tr>)}</tbody></table>
      </div>}
      <div className="panel-header"><button disabled={!page} onClick={()=>setPage(page-1)}>Previous page</button>{' '}
        <button disabled={portfolio.items.length<20} onClick={()=>setPage(page+1)}>Next page</button></div>
    </section>}
  </div></main>
}

export const decisionPrompts = {
  approve: {title:'Approve proposal', description:'Approve the current proposal version and its assumptions as the local demonstration user.',
    confirm:'Confirm local approval'},
  simulate: {title:'Simulate corrective action', description:'Record a simulated action and its modeled outcome in the local history.',
    confirm:'Confirm simulation'},
} as const
type ConfirmAction = keyof typeof decisionPrompts

export function DecisionDialog({ action, onConfirm, onDismiss }: {
  action: ConfirmAction; onConfirm:()=>void; onDismiss:()=>void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(()=>{dialog.current?.showModal()},[])
  const prompt = decisionPrompts[action]
  function dismiss() {
    dialog.current?.close()
    onDismiss()
  }
  return <dialog ref={dialog} className="approval-dialog" aria-labelledby="decision-heading" aria-describedby="decision-description"
    onCancel={event=>{event.preventDefault();dismiss()}}>
    <h2 id="decision-heading">{prompt.title}</h2><p id="decision-description">{prompt.description}</p>
    <div className="form-actions"><button type="button" autoFocus onClick={dismiss}>Go back</button>
      <button type="button" className="action primary" onClick={()=>{dialog.current?.close();onConfirm()}}>{prompt.confirm}</button></div>
  </dialog>
}

export function Remediations() {
  const [params,setParams] = useSearchParams()
  const id = params.get('id')
  const [list,setList] = useState<Proposal[]>([])
  const [listBusy,setListBusy] = useState(true)
  const [detail,setDetail] = useState<ProposalDetail>()
  const [verified,setVerified] = useState<Opportunity>()
  const [state,setState] = useState('')
  const [page,setPage] = useState(0)
  const [reason,setReason] = useState('')
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const [refresh,setRefresh] = useState(0)
  const [confirmation,setConfirmation] = useState<ConfirmAction>()
  const promptTrigger = useRef<HTMLButtonElement>(null)
  const focusDetail = useRef<HTMLElement>(null)
  const active = detail?.proposal
  useEffect(()=>{
    let current = true
    setListBusy(true)
    void portfolioRequest<Proposal[]>(`/remediations?limit=20&offset=${20*page}${state?`&state=${state}`:''}`)
      .then(rows=>{if (current) setList(rows)},e=>{if (current) setError(e.message)})
      .finally(()=>{if(current) setListBusy(false)})
    return ()=>{current=false}
  },[page,state,refresh])
  useEffect(()=>{
    if (!id) return
    let current = true
    setDetail(undefined);setVerified(undefined);setReason('')
    void portfolioRequest<ProposalDetail>(`/remediations/${id}`)
      .then(value=>{if (current) setDetail(value)},e=>{if(current) setError(e.message)})
    return ()=>{current=false}
  },[id])
  useEffect(()=>{
    if (!active?.opportunity_id) return
    let current = true
    const path = `/opportunities/${active.opportunity_id}?limit=1`
    void portfolioRequest<{opportunity:Opportunity}>(path).then(value=>{if(current) setVerified(value.opportunity)},()=>{})
    return ()=>{current=false}
  },[active?.opportunity_id])
  useEffect(()=>{ if (active?.id) focusDetail.current?.focus() },[active?.id])

  async function act(action:string, confirmed=false) {
    if (!active || busy) return
    if (action!=='simulate' && reason.trim().length<4) {setError('Enter a decision reason of at least four characters.');return}
    if ((action==='approve' || action==='simulate') && !confirmed) {
      setConfirmation(action)
      return
    }
    setConfirmation(undefined)
    setBusy(true);setError('')
    try {
      const path=`/remediations/${active.id}`
      if (action==='simulate') await portfolioRequest(path+'/simulate',{version:active.version,confirm:true})
      else if(action==='revise') await portfolioRequest(path+'/revise',{version:active.version,reason,scenario:null})
      else await portfolioRequest(path+'/transition',{action,version:active.version,reason,confirm:action==='approve' && confirmed})
      setDetail(await portfolioRequest(path));setRefresh(v=>v+1);setReason('')
    } catch(e) {setError(e instanceof Error ? e.message : 'The action failed.')} finally {setBusy(false)}
  }

  const actions = active?.state==='draft' ? ['submit','cancel'] :
    active?.state==='pending_approval' ? ['approve','reject','request_changes','cancel'] :
    active?.state==='approved' ? ['simulate','revise','cancel'] :
    active?.state==='changes_requested' ? ['revise','cancel'] : []
  return <main className="content"><PageHeading title="Remediation Center"
    description="Review proposed actions, record local approval decisions, and inspect simulated outcomes."/><div className="audit-results">
    {error && <Notice kind="alert">{error}</Notice>}
    {id && !detail && !error && <Notice>Loading proposal and approval history…</Notice>}
    {detail && active && <section ref={focusDetail} tabIndex={-1} className="panel" aria-label="Proposal details">
      <div className="panel-header bridge-heading"><h2>Proposal details</h2>
        <span className="status-pill" data-state={active.state}>{label(active.state)}</span></div>
      <p>{active.owner} · Version {active.version} · Local demonstration</p>
      <div className="report-summary"><h3>Proposed corrective action</h3><p>{active.action}</p></div>
      {verified && <Figures values={Object.fromEntries(verified.exposures.map(e=>[e.classification,e.amount]))} />}
      <p><Link className="investigation-link" to={`/opportunities?opportunity=${active.opportunity_id}`}>Open verified evidence →</Link></p>
      <p>Actual realized benefit is unavailable.</p>
      {(active.justification || active.risks?.length || active.requirements?.length) &&
        <details className="fact-details"><summary>Justification, requirements, and risks</summary>
          <p>{active.justification}</p>{[...active.requirements??[],...active.risks??[]].map(text=><p key={text}>{text}</p>)}
        </details>}
      {active.modeled_outcome && <><p><strong>{active.state==='approved'||active.state==='simulated' ? 'Approved modeled benefit' : 'Modeled potential benefit'}</strong></p><Estimates result={active.modeled_outcome}/></>}
      {actions.length>0 && <div className="audit-controls form-actions"><label>Decision reason<input value={reason} onChange={e=>setReason(e.target.value)} maxLength={500}/></label>
        {actions.map(action=><button key={action} disabled={busy} onClick={event=>{
          promptTrigger.current=event.currentTarget
          void act(action)
        }}>{({submit:'Submit for approval',approve:'Approve proposal',reject:'Reject proposal',request_changes:'Request changes',simulate:'Simulate approved proposal',revise:'Revise and clear assumptions',cancel:'Cancel proposal'} as Record<string,string>)[action]}</button>)}
      </div>}
      {confirmation && <DecisionDialog action={confirmation} onConfirm={()=>void act(confirmation,true)}
        onDismiss={()=>{setConfirmation(undefined);promptTrigger.current?.focus()}} />}
      <div className="panel-header"><h3>Approval history</h3></div>
      {detail.history.length===0 && <p>No approval decisions have been recorded.</p>}
      <ul className="timeline">{detail.history.map(event=><li key={event.id}>{event.actor} · {label(event.previous_state)} → {label(event.new_state)} · v{event.version} · {event.reason}</li>)}</ul>
      {detail.simulations.map(sim=><section className="simulation-summary" key={sim.id} aria-label="Simulated outcome">
        <div className="panel-header"><h3>Simulated outcome</h3></div>
        <p>{sim.realized_explanation} Actual realized benefit is unavailable.</p>{sim.simulated_financial_outcome && <Estimates result={sim.simulated_financial_outcome}/>}
      </section>)}
    </section>}
    <section className="panel" aria-label="Proposals">
      <div className="panel-header"><h2>Proposals and approvals</h2><p className="inline-note">Simulation only · Decisions are attributed to the local demonstration user.</p></div>
      <div className="audit-controls audit-form"><label>Proposal status<select aria-label="Proposal status" value={state} onChange={e=>{setState(e.target.value);setPage(0)}}>
        <option value="">All states</option>{['pending_approval','draft','approved','rejected','changes_requested','simulated','cancelled'].map(v=><option key={v} value={v}>{label(v)}</option>)}</select></label></div>
      {listBusy ? <Notice>Loading proposals…</Notice> : !list.length && <p>No proposals in this view. <Link className="investigation-link" to="/opportunities">Explore verified opportunities</Link>.</p>}
      {list.length>0 && <div className="table-scroll" tabIndex={0} role="region" aria-label="Remediation proposals table"><table className="data-table">
        <thead><tr><th scope="col">Corrective action</th><th scope="col">Business function</th><th scope="col">Status</th></tr></thead>
        <tbody>{list.map(p=><tr key={p.id}>
          <td><button className="table-link investigation-link" onClick={()=>setParams({id:p.id})}>{p.action}</button></td>
          <td>{p.owner}</td><td><span className="status-pill" data-state={p.state}>{label(p.state)}</span></td>
        </tr>)}</tbody></table></div>}
      <div className="panel-header"><button disabled={!page} onClick={()=>setPage(page-1)}>Previous page</button>{' '}<button disabled={list.length<20} onClick={()=>setPage(page+1)}>Next page</button></div>
    </section>
  </div></main>
}
