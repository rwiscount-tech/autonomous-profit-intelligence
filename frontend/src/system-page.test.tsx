import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { Phase7Evaluation } from './system-page'
import summary from './phase7-summary.json'

it('presents measured challenge populations and leaves case-level data outside the frontend', () => {
  const html = renderToStaticMarkup(<Phase7Evaluation/>)
  expect(html).toContain('Frozen synthetic dataset')
  expect(html).toContain(`${summary.population.genuine} genuine events`)
  expect(html).toContain('ambiguous cases assessed separately')
  expect(html).toContain('Independent verification')
  expect(html).toContain(summary.verified.financial_mae_usd_all_genuine)
  expect(summary).not.toHaveProperty('cases')
  expect(summary).not.toHaveProperty('manifest_sha256')
})

it('separates the independent confirmation first pass from Phase 7 post-fix results', async () => {
  const { default: confirmation } = await import('./phase7b-summary.json')
  const html = renderToStaticMarkup(<Phase7Evaluation report={confirmation} firstPass />)
  expect(html).toContain('Independent synthetic seed · first-pass results')
  expect(html).toContain('Phase 7B confirmation evaluation')
  expect(html).toContain('USD 0.00')
  expect(html).not.toContain('post-fix results')
  expect(confirmation).not.toHaveProperty('cases')
})
