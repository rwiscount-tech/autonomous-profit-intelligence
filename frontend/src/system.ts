export interface SystemInfo {
  name: string
  version: string
  environment: string
  execution_mode: string
}

export type SystemState =
  | { status: 'loading' }
  | { status: 'offline' }
  | { status: 'ready' | 'unavailable'; info: SystemInfo }

function isSystemInfo(value: unknown): value is SystemInfo {
  return typeof value === 'object' && value !== null &&
    'name' in value && typeof value.name === 'string' &&
    'version' in value && typeof value.version === 'string' &&
    'environment' in value && typeof value.environment === 'string' &&
    'execution_mode' in value && typeof value.execution_mode === 'string'
}

async function readSystemInfo(signal: AbortSignal): Promise<SystemInfo> {
  const response = await fetch('/api/v1/system/info', { signal, cache: 'no-store' })
  if (!response.ok) throw new Error('System information is unavailable')
  const info: unknown = await response.json()
  if (!isSystemInfo(info)) throw new Error('Invalid system information')
  return info
}

async function checkReadiness(signal: AbortSignal): Promise<boolean> {
  try {
    const response = await fetch('/health/ready', { signal, cache: 'no-store' })
    if (!response.ok) return false
    const body: unknown = await response.json()
    return typeof body === 'object' && body !== null &&
      'status' in body && body.status === 'ready'
  } catch {
    return false
  }
}

export async function loadSystem(signal: AbortSignal): Promise<SystemState> {
  try {
    const [info, ready] = await Promise.all([
      readSystemInfo(signal),
      checkReadiness(signal),
    ])
    return { status: ready ? 'ready' : 'unavailable', info }
  } catch {
    return { status: 'offline' }
  }
}
