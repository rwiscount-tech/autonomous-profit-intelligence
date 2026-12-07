import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { expect, it } from 'vitest'
import { Navigation, classificationLabel } from './design'
import { ExecutiveMetrics, OverviewContent } from './overview'
import { bridgeRows, type Comparison } from './performance'
import { equalYearComparison } from './reporting-period'
import { DecisionDialog } from './portfolio'
import { stageLabels } from './investigations'

it('exposes one active destination and six labeled navigation links', () => {
  const html = renderToStaticMarkup(<MemoryRouter initialEntries={['/opportunities']}><Navigation/></MemoryRouter>)
  expect(html.match(/href=/g)).toHaveLength(6)
  expect(html.match(/aria-current="page"/g)).toHaveLength(1)
  expect(html).toMatch(/aria-current="page"[^>]+href="\/opportunities"/)
  expect(html).toContain('System &amp; Evaluation')
})

it('renders authoritative period figures and distinguishes missing data from zero', () => {
  const html = renderToStaticMarkup(<ExecutiveMetrics period={{
    start_date:'2024-01-01',end_date_exclusive:'2025-01-01',net_sales:'45000000.00',
    contribution_profit:'9400000.00',contribution_margin_pct:'20.89',
  }} />)
  expect(html).toContain('$45M')
  expect(html).toContain('$9.4M')
  expect(html).toContain('20.89%')
  expect(html).toContain('<dd>—</dd>')
  expect(renderToStaticMarkup(<OverviewContent state={{status:'loading'}}/>)).toContain('role="status"')
  expect(['observed_historical_loss','preventable_outstanding_payment','observed_policy_variance'].map(classificationLabel))
    .toEqual(['Historical cash exposure','Outstanding payment exposure','Observed policy variance'])
})

it('reconciles signed bridge moves and withholds a bridge for insufficient period coverage', () => {
  const bridge: Comparison['margin_bridge'] = {
    previous:'100.00',current:'71.30',change:'-28.70',
    components:{gross_cogs:'-30.00',volume:'2.00',refunds:'-0.50',mix:'-0.15',residual:'-0.05'},
  }
  const result = bridgeRows(bridge)
  expect(result.balanced).toBe(true)
  expect(result.rows.at(-1)?.range).toEqual([-28.7,0])
  expect(bridgeRows({...bridge,current:'72.30'}).balanced).toBe(false)
  expect(equalYearComparison('2023-02-01',{start_date:'2024-01-01',end_date_exclusive:'2025-01-01'})).toBeUndefined()
})

it('uses separate approval and simulation confirmations and distinct partial status wording', () => {
  const noop = () => {}
  const approval = renderToStaticMarkup(<DecisionDialog action="approve" onConfirm={noop} onDismiss={noop}/>)
  const simulation = renderToStaticMarkup(<DecisionDialog action="simulate" onConfirm={noop} onDismiss={noop}/>)
  expect(approval).toContain('Confirm local approval')
  expect(approval).toContain('current proposal version')
  expect(simulation).toContain('Confirm simulation')
  expect(simulation).toContain('simulated action')
  expect(stageLabels.completed_with_limitations).toBe('Completed with limitations')
})
