import { NavLink, Route, Routes } from 'react-router'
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
  return (
    <div className="app">
      <header className="topbar">
        <span className="brand">AI Job Prep</span>
        <nav>
          <NavLink to="/" end>
            Home
          </NavLink>
          <NavLink to="/interviews/new">New interview</NavLink>
          <NavLink to="/progress">Progress</NavLink>
          <NavLink to="/resume">Resume</NavLink>
          <NavLink to="/costs">Costs</NavLink>
          <NavLink to="/settings">Settings</NavLink>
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
