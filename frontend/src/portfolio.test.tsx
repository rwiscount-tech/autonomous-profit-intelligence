import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, expect, it, vi } from 'vitest'
import { CandidateCounts, Estimates, portfolioRequest, ScenarioFields, VerificationEvidence } from './portfolio'

afterEach(()=>vi.unstubAllGlobals())

it('shows original and recalculated classifications and source evidence',()=>{
  const evidence={ entity:'invoice', record_id:'source-invoice',fields:{ amount:'120.00' } }
  const original={ finding_id:'candidate',status:'supported_candidate',subtype:'repeat_cash',category:'expense',
    supporting_evidence:[evidence],contradictory_evidence:[],
    exposure:[{classification:'observed_historical_loss',amount:'120.00',lower_bound:'120.00',upper_bound:'120.00'}] }
  const html=renderToStaticMarkup(<VerificationEvidence value={{id:'verification',candidate_id:'candidate',
    original,recalculated:{...original,contradictory_evidence:[evidence]},outcome:'verified_with_limitations',
    limitations:['No refund recorded.'],reason:'Source amounts reconcile.',discrepancies:{observed_historical_loss:'0.00'}}}/>)
  expect(html).toContain('$120.00')
  expect(html).toContain('Contradictory records and adjustments')
  expect(html).toContain('No refund recorded.')
})

it('sends explicit version and confirmation and surfaces a server transition conflict',async()=>{
  const fetch=vi.fn().mockResolvedValue(new Response(null,{status:409}))
  vi.stubGlobal('fetch',fetch)
  await expect(portfolioRequest('/remediations/fixture/simulate',{version:2,confirm:true})).rejects.toThrow('state or version')
  expect(fetch).toHaveBeenCalledWith('/api/v1/remediations/fixture/simulate',expect.objectContaining({
    method:'POST',body:'{"version":2,"confirm":true}',
  }))
})

it('separates persisted pending candidates from verification outcomes',()=>{
  const html = renderToStaticMarkup(<CandidateCounts outcomes={{pending_verification:3,verified:2,rejected:1}}/>)
  expect(html).toContain('3 persisted candidates awaiting verification')
  expect(html).toContain('<dt>verified</dt><dd>2</dd>')
  expect(html).toContain('<dt>rejected</dt><dd>1</dd>')
})

it('labels prevention and promotion inputs and displays negative modeled contribution separately',()=>{
  const prevention = renderToStaticMarkup(<ScenarioFields kind="payment_prevention"/>)
  expect(prevention).toContain('Preventable proportion')
  expect(prevention).toContain('legally and operationally')
  const promotion = renderToStaticMarkup(<ScenarioFields kind="promotion_improvement"/>)
  expect(promotion).toContain('Assumed demand contribution loss (USD)')
  expect(promotion).toContain('fixed volume and unchanged economics')
  const outcome = renderToStaticMarkup(<Estimates result={{roi_pct:null,payback_months:null,estimates:[
    {classification:'conditional_gross_contribution_improvement',amount:'20'},
    {classification:'assumed_demand_contribution_loss',amount:'32'},
    {classification:'modeled_net_contribution_improvement',amount:'-12'},
  ]}}/>)
  expect(outcome).toMatch(/modeled net contribution improvement<\/dt><dd[^>]*>-\$12\.00/)
  expect(outcome).toContain('Estimated ROI unavailable')
})
