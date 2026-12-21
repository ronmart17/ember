import { Compass } from 'lucide-react'
import { Route, Routes, useNavigate } from 'react-router-dom'
import { About } from './components/about/About'
import { EmptyState } from './components/common/EmptyState'
import { Credibility } from './components/credibility/Credibility'
import { AppShell } from './components/layout/AppShell'
import { OurPool } from './components/pool/OurPool'
import { ScoutingReport } from './components/scouting/ScoutingReport'
import { SeriesSetup } from './components/setup/SeriesSetup'

function NotFound() {
  const navigate = useNavigate()
  return (
    <EmptyState
      icon={Compass}
      title="This page does not exist"
      description="The link may be old, or the screen may not be available yet."
      action={{ label: 'Go to series setup', onClick: () => navigate('/') }}
    />
  )
}

export default function App() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<SeriesSetup />} />
        <Route path="/scout/:teamId?" element={<ScoutingReport />} />
        <Route path="/pool/:teamId?" element={<OurPool />} />
        <Route path="/credibility" element={<Credibility />} />
        <Route path="/about" element={<About />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </AppShell>
  )
}
