import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, expect, it, vi } from 'vitest'
import { InvestigationReport, requestInvestigation } from './investigations'

afterEach(() => vi.unstubAllGlobals())

it('submits the actual objective and surfaces the provider availability error', async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json({ error: { message: 'Live AI requires OPENAI_API_KEY.' } }, { status: 409 }))
  vi.stubGlobal('fetch', fetch)
  const input = { objective: 'Investigate recorded contribution drivers.', mode: 'live_ai' }
  await expect(requestInvestigation('', input)).rejects.toThrow('Live AI requires OPENAI_API_KEY.')
  expect(fetch).toHaveBeenCalledWith('/api/v1/investigations', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input),
  })
})

it('renders execution mode and tool-derived exposure in an investigation report', () => {
  const html = renderToStaticMarkup(<InvestigationReport report={{
    mode: 'deterministic_demo', summary: 'Test report', observations: ['Observed movement'],
    duration_ms: 1200, termination: 'evidence_collection_ended',
    financial_exposure: { observed_policy_variance: '290.50' }, hypotheses: [], findings: [],
    limitations: ['Independent verification is pending.'], unresolved: [], follow_up: [], assumptions: [],
    usage: { tool_invocations: 2, model_requests: 0, input_tokens: 0, output_tokens: 0 },
    calculations: {},
  }} />)
  expect(html).toContain('Deterministic Investigation Demo')
  expect(html).toContain('$290.50')
  expect(html).toContain('2 tool calls')
  expect(html).toContain('Independent verification is pending.')
})
