import { useEffect, useState } from 'react'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router'
import { type Me, UNAUTHORIZED_EVENT, api } from './api/client'
import { AccountContext } from './account'
import { AuthPage } from './pages/AuthPage'
import { CostsPage } from './pages/CostsPage'
import { Home } from './pages/Home'
import { InterviewRoom } from './pages/InterviewRoom'
import { NewInterview } from './pages/NewInterview'
import { PersonaEditor } from './pages/PersonaEditor'
import { ProgressPage } from './pages/ProgressPage'
import { ReportPage } from './pages/ReportPage'
import { ResumePage } from './pages/ResumePage'
import { Settings } from './pages/Settings'

const LOCAL: Me = { mode: 'local', signup_open: false, user: null }

export function App() {
  const { pathname } = useLocation()
  // undefined while loading; an older backend without /api/auth is treated as local.
  const [me, setMe] = useState<Me | undefined>(undefined)

  useEffect(() => {
    api.me().then(setMe, () => setMe(LOCAL))
    const signedOut = () =>
      setMe((m) => (m && m.mode === 'hosted' ? { ...m, user: null } : m))
    window.addEventListener(UNAUTHORIZED_EVENT, signedOut)
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, signedOut)
  }, [])

  // No "start" button where you'd be leaving a live interview or are already starting one.
  const showCta = pathname !== '/interviews/new' && !/^\/interviews\/[^/]+$/.test(pathname)
  const needsSignIn = me?.mode === 'hosted' && !me.user

  async function signOut() {
    await api.logout().catch(() => {})
    setMe((m) => (m ? { ...m, user: null } : m))
  }

  return (
    <AccountContext.Provider value={{ me: me ?? LOCAL, setMe }}>
      <div className="app">
        <header className="topbar">
          <Link to="/" className="brand">
            AI Job Prep
          </Link>
          {me && !needsSignIn && (
            <nav>
              <NavLink to="/" end>
                Home
              </NavLink>
              <NavLink to="/resume">Resume</NavLink>
              <NavLink to="/progress">Progress</NavLink>
              <NavLink to="/costs">Costs</NavLink>
              <NavLink to="/settings">Settings</NavLink>
              {showCta && (
                <Link className="button secondary nav-cta" to="/interviews/new">
                  Start interview
                </Link>
              )}
              {me.mode === 'hosted' && me.user && (
                <span className="account-menu small">
                  <span className="muted" title={me.user.email ?? ''}>
                    {me.user.email}
                  </span>
                  <button type="button" className="link" onClick={() => void signOut()}>
                    Sign out
                  </button>
                </span>
              )}
            </nav>
          )}
        </header>
        <main>
          {me === undefined ? (
            <p className="muted">Loading…</p>
          ) : needsSignIn ? (
            <AuthPage signupOpen={me.signup_open} onDone={setMe} />
          ) : (
            <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/resume" element={<ResumePage />} />
              <Route path="/interviews/new" element={<NewInterview />} />
              <Route path="/interviews/:id" element={<InterviewRoom />} />
              <Route path="/interviews/:id/report" element={<ReportPage />} />
              <Route path="/progress" element={<ProgressPage />} />
              <Route path="/costs" element={<CostsPage />} />
              <Route path="/jobs/:jobId/persona" element={<PersonaEditor />} />
              <Route path="/settings" element={<Settings />} />
            </Routes>
          )}
        </main>
      </div>
    </AccountContext.Provider>
  )
}
