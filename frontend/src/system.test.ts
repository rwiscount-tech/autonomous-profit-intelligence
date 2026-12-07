import { afterEach, describe, expect, it, vi } from 'vitest'
import { loadSystem } from './system'

const info = {
  name: 'Autonomous Profit Intelligence Engine',
  version: '0.1.0',
  environment: 'development',
  execution_mode: 'demonstration',
}

afterEach(() => vi.unstubAllGlobals())

describe('system connectivity', () => {
  it.each([
    [200, 'ready'],
    [503, 'unavailable'],
  ] as const)('maps a readiness response of %s to %s', async (statusCode, status) => {
    const fetch = vi.fn()
      .mockResolvedValueOnce(Response.json(info))
      .mockResolvedValueOnce(Response.json({ status: 'ready' }, { status: statusCode }))
    vi.stubGlobal('fetch', fetch)
    const signal = new AbortController().signal

    await expect(loadSystem(signal)).resolves.toEqual({ status, info })
    expect(fetch).toHaveBeenNthCalledWith(1, '/api/v1/system/info', { signal, cache: 'no-store' })
    expect(fetch).toHaveBeenNthCalledWith(2, '/health/ready', { signal, cache: 'no-store' })
  })

  it('reports an offline state when system metadata is unreachable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Network error')))
    await expect(loadSystem(new AbortController().signal)).resolves.toEqual({ status: 'offline' })
  })
})
