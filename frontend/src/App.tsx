import { NavLink, Route, Routes } from 'react-router'
import { Home } from './pages/Home'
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
          <NavLink to="/settings">Settings</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/settings" element={<Settings />} />
        </Routes>
      </main>
    </div>
  )
}
