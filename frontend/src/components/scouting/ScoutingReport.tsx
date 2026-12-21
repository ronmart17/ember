import { TeamReport } from './TeamReport'

export function ScoutingReport() {
  return (
    <TeamReport
      side="opponent"
      heading="Scouting report"
      noTeam={{
        title: 'No opponent to scout yet',
        description: 'Choose the team you are preparing for and their players, pools and draft habits appear here.',
      }}
    />
  )
}
