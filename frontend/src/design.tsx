import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'

export const destinations = [
  ['/overview', 'Executive Overview'], ['/audit', 'Enterprise Audit'],
  ['/investigations', 'Investigations'], ['/opportunities', 'Opportunities'],
  ['/remediations', 'Remediation'], ['/system', 'System & Evaluation'],
] as const

export const classifications: Record<string, string> = {
  observed_historical_loss: 'Historical cash exposure',
  preventable_outstanding_payment: 'Outstanding payment exposure',
  observed_policy_variance: 'Observed policy variance',
}
export const classificationLabel = (key: string) => classifications[key] ?? key.replaceAll('_', ' ')
export const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
export const compactUSD = new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', notation: 'compact', minimumFractionDigits: 0, maximumFractionDigits: 2,
})
export const count = new Intl.NumberFormat('en-US')
export const money = (amount: string | number) => usd.format(Number(amount))

export function Navigation() {
  return <nav className="navigation" aria-label="Application"><ul>
    {destinations.map(([to, label]) => <li key={to}><NavLink className="destination" to={to}>{label}</NavLink></li>)}
  </ul></nav>
}

export function PageHeading({ section, title, description, action }: {
  section?: string; title: string; description?: string; action?: ReactNode
}) {
  return <header className="page-heading">
    <div>{section && <p className="eyebrow">{section}</p>}<h1>{title}</h1>
      {description && <p className="page-description">{description}</p>}
    </div>{action}
  </header>
}

export function Metric({ label, value, detail, tone }: {
  label: string; value: ReactNode; detail?: ReactNode; tone?: 'adverse' | 'favorable'
}) {
  return <div className={`metric${tone ? ' metric-' + tone : ''}`}>
    <dt>{label}</dt><dd>{value}</dd>{detail && <div className="metric-detail">{detail}</div>}
  </div>
}

export function Notice({ children, kind = 'status' }: { children: ReactNode; kind?: 'status' | 'alert' }) {
  return <p className={`notice notice-${kind}`} role={kind}>{children}</p>
}
