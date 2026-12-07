import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, expect, it, vi } from 'vitest'
import { AuditResults, runAnalytics } from './audit'

afterEach(() => vi.unstubAllGlobals())

it('starts a bounded real request and renders the measured disposition and evidence', async () => {
  const period = { start: '2024-01-01', end: '2025-01-01' }
  const fetch = vi.fn().mockResolvedValue(Response.json({
    execution_id: 'run-id', reporting_period: period, duration_ms: 1550,
    anomaly_count: 3, candidate_count: 1, legitimate_count: 1, insufficient_count: 1,
    findings: [{
      finding_id: 'finding-id', category: 'expense', status: 'supported_candidate', subtype: 'payment_allocation',
      root_cause: 'Allocated cash exceeded the payable.', methodology: 'Cash less payable.',
      period, evidence_completeness: 'sufficient_for_candidate',
      exposure: [{ classification: 'observed_historical_loss', amount: '102.25', lower_bound: '102.25', upper_bound: '102.25' }],
      assumptions: [], unresolved_questions: [], contradictory_evidence: [],
      supporting_evidence: [{ entity: 'invoice', record_id: 'invoice-key', purpose: 'Recorded payable',
                              fields: { net_payable: '400.00', allocated_cash: '502.25' } }],
    }],
    limitations: [],
  }))
  vi.stubGlobal('fetch', fetch)
  const signal = new AbortController().signal
  const result = await runAnalytics(signal, period)
  expect(fetch).toHaveBeenCalledWith('/api/v1/analytics/baseline/run', {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scope: { period } }),
  })
  const html = renderToStaticMarkup(<AuditResults result={result} />)
  expect(html).toContain('Supported candidates')
  expect(html).toContain('Legitimate activity')
  expect(html).toContain('Insufficient evidence')
  expect(html).toContain('$102.25')
  expect(html).toContain('invoice-key')
})

it('reports an uninitialized dataset without returning fabricated results', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 409 })))
  await expect(runAnalytics(new AbortController().signal)).rejects.toThrow('Generate an enterprise dataset')
})
