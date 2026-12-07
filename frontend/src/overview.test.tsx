import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { fetchOverview, OverviewContent } from './overview'

afterEach(() => vi.unstubAllGlobals())

describe('enterprise overview', () => {
  it('fetches and renders separate annual and full-period figures', async () => {
    const annual = {
      start_date: '2024-01-01', end_date_exclusive: '2025-01-01',
      net_sales: '2043210000.00', contribution_profit: '721134000.00',
      contribution_margin_pct: '35.29',
    }
    const fetch = vi.fn().mockResolvedValue(Response.json({
      status: 'generated', enterprise_name: 'Meridian Retail Group', currency: 'USD',
      store_count: 1500, vendor_count: 800, product_count: 10000, fact_count: 300012,
      fact_counts: { sale: 189000 },
      full_period: { ...annual, start_date: '2023-01-01', net_sales: '4054321000.00' },
      latest_complete_12_months: annual,
    }))
    vi.stubGlobal('fetch', fetch)
    const signal = new AbortController().signal
    const state = await fetchOverview(signal)
    const html = renderToStaticMarkup(<OverviewContent state={state} />)
    expect(fetch).toHaveBeenCalledWith('/api/v1/enterprise/overview', { signal, cache: 'no-store' })
    expect(html).toContain('Meridian Retail Group')
    expect(html).toContain('Latest complete 12 months')
    expect(html).toContain('$2,043,210,000.00')
    expect(html).toContain('Full reporting period')
    expect(html).toContain('$4,054,321,000.00')
    expect(html).toContain('300,012')
  })

  it('shows the uninitialized server response without fabricated metrics', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ status: 'uninitialized' })))
    const state = await fetchOverview(new AbortController().signal)
    const html = renderToStaticMarkup(<OverviewContent state={state} />)
    expect(html).toContain('Generate a synthetic dataset')
    expect(html).not.toContain('Net sales')
  })

  it('rejects an unsuccessful HTTP response and renders an error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 503 })))
    await expect(fetchOverview(new AbortController().signal)).rejects.toThrow('unavailable')
    expect(renderToStaticMarkup(<OverviewContent state={{ status: 'error' }} />)).toContain('role="alert"')
  })
})
