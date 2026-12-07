import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, useLocation, Route, Routes } from 'react-router-dom'
import { loadSystem } from './system'
import type { SystemState } from './system'
import { ExecutiveOverview } from './overview'
import { EnterpriseAudit } from "./audit"
import { Investigations } from "./investigations"
import { Opportunities, Remediations } from './portfolio'
import { Navigation } from './design'
import { SystemPage } from './system-page'
import './styles.css'

const statusLabel = {
  loading: 'Checking connection',
  ready: 'Backend ready',
  unavailable: 'Backend not ready',
  offline: 'Backend unreachable',
}

function App() {
  const [system, setSystem] = useState<SystemState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo(0,0) }, [pathname])

  useEffect(() => {
    const controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(8000)])
    void loadSystem(signal).then((result) => {
      if (!controller.signal.aborted) setSystem(result)
    })
    return () => controller.abort()
  }, [attempt])

  function refresh() {
    setSystem({ status: 'loading' })
    setAttempt((value) => value + 1)
  }

  return (
    <div className="shell min-h-screen md:grid">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <aside className="sidebar">
        <Link className="brand" to="/overview">
          <span className="brand-mark" aria-hidden="true"><i/><i/><i/></span>
          <span>Autonomous Profit<br/>Intelligence</span>
        </Link>
        <Navigation />
        <div className="sidebar-context"><span className="tenant-mark" aria-hidden="true">MR</span><div>
          <strong>Meridian Retail Group</strong><small>Synthetic demonstration</small>
        </div></div>
      </aside>

      <div className="min-w-0" id="main-content" tabIndex={-1}>
        <header className="topbar flex flex-wrap items-center justify-between gap-3">
          <span className="mode"><strong>Meridian Retail Group</strong><span className="header-separator">/</span>Synthetic demonstration</span>
          <span className={`connection connection-${system.status}`} role="status">
            <span className="dot" aria-hidden="true" />{statusLabel[system.status]}
          </span>
        </header>

        <Routes>
          <Route path="/overview" element={<ExecutiveOverview />} />
          <Route path="/audit" element={<EnterpriseAudit />} />
          <Route path="/investigations" element={<Investigations />} />
          <Route path="/opportunities" element={<Opportunities />} />
          <Route path="/remediations" element={<Remediations />} />
          <Route path="/system" element={<SystemPage system={system} refresh={refresh} />} />
          <Route path="*" element={<Navigate replace to="/overview" />} />
        </Routes>
      </div>
    </div>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode><BrowserRouter><App /></BrowserRouter></StrictMode>,
)
