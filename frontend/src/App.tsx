import { Link, NavLink, Route, Routes, useLocation } from 'react-router'
import { CostsPage } from './pages/CostsPage'
import { Home } from './pages/Home'
import { InterviewRoom } from './pages/InterviewRoom'
import { NewInterview } from './pages/NewInterview'
import { PersonaEditor } from './pages/PersonaEditor'
import { ProgressPage } from './pages/ProgressPage'
import { ReportPage } from './pages/ReportPage'
import { ResumePage } from './pages/ResumePage'
import { Settings } from './pages/Settings'

export function App() {
  const { pathname } = useLocation()
  // No "start" button where you'd be leaving a live interview or are already starting one.
  const showCta = pathname !== '/interviews/new' && !/^\/interviews\/[^/]+$/.test(pathname)
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">
          AI Job Prep
        </Link>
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
        </nav>
      </header>
      <main>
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
      </main>
    </div>
  )
}
