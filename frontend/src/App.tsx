import { Route, Routes, useNavigate } from 'react-router-dom'
import { About } from './components/about/About'
import { EmptyState } from './components/common/EmptyState'
import { Credibility } from './components/credibility/Credibility'
import { AppShell } from './components/layout/AppShell'
import { LiveSeries } from './components/live/LiveSeries'
import { OurPool } from './components/pool/OurPool'
import { ScoutingReport } from './components/scouting/ScoutingReport'
import { SeriesSetup } from './components/setup/SeriesSetup'
import { SeriesSimulator } from './components/simulator/SeriesSimulator'

function NotFound() {
  const navigate = useNavigate()
  return (
    <EmptyState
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
        <Route path="/simulator" element={<SeriesSimulator />} />
        <Route path="/live" element={<LiveSeries />} />
        <Route path="/credibility" element={<Credibility />} />
        <Route path="/about" element={<About />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </AppShell>
  )
}
