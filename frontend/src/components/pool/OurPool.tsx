import { TeamReport } from '@/components/scouting/TeamReport'

export function OurPool() {
  return (
    <TeamReport
      side="our"
      heading="Champion pool"
      noTeam={{
        title: 'Your team is not set',
        description: 'Choose your team to see each player’s pool the way opponents see it.',
      }}
    />
  )
}
