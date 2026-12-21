import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { TeamLogo } from '@/components/common/TeamLogo'
import { Skeleton } from '@/components/ui/skeleton'
import { daysBetween, formatDate, percent, plural } from '@/lib/format'
import { useDataInfo, usePools, usePredictions, useTeams } from '@/lib/queries'
import type { Side } from '@/lib/scouting'
import { useSeries } from '@/lib/series-context'
import type { TeamSummary } from '@/lib/types'
import { CalendarX, TriangleAlert, Users } from 'lucide-react'
import { useEffect } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { BurnedBar } from './BurnedBar'
import { ModelQualityBadge } from './ModelQualityBadge'
import { OtherPlayers } from './OtherPlayers'
import { PlayerCard, PlayerCardSkeleton, RecentBurnMark, SignatureMark } from './PlayerCard'
import { TeamTendencies } from './TeamTendencies'

const STALE_DAYS = 60

interface TeamReportProps {
  side: Side
  heading: string
  noTeam: { title: string; description: string }
}

/** Team page shared by Scouting (opponent) and Our Pool. The URL decides the team. */
export function TeamReport(props: TeamReportProps) {
  const { side, noTeam } = props
  const { teamId: routeId } = useParams()
  const { config, setTeam } = useSeries()
  const navigate = useNavigate()
  const query = useTeams()

  const teamId = routeId ?? config.teamIds[side]
  const team = query.data?.teams.find((t) => t.team_id === teamId)
  const knownId = team?.team_id

  useEffect(() => {
    if (knownId) setTeam(side, knownId)
  }, [knownId, side, setTeam])

  if (query.isError) {
    return <ErrorState title="Teams could not be loaded" error={query.error} onRetry={() => query.refetch()} />
  }
  if (query.isPending) return <BoardSkeleton />
  if (!team) {
    return <EmptyState icon={Users} {...noTeam} action={{ label: 'Choose teams', onClick: () => navigate('/') }} />
  }
  return <Report key={team.team_id} {...props} team={team} />
}

function Report({ side, heading, team }: TeamReportProps & { team: TeamSummary }) {
  const { config, setWindow } = useSeries()
  const { burned, dateFrom, dateTo } = config
  const window = { dateFrom, dateTo }
  const pools = usePools(team.team_id, window)
  const predictions = usePredictions(team.team_id, burned)
  const { data: info } = useDataInfo()

  const latest = predictions.data?.latest_series
  const idleDays = latest && info ? daysBetween(latest.date, info.last_game) : 0
  const byPlayer = new Map(predictions.data?.players.map((p) => [p.player_id, p]))
  const players = pools.data?.players ?? []
  const inLineup = players.filter((p) => p.in_lineup)
  // Teams that lost their lineup (or a window that ends before it) still get a board
  const board = inLineup.length ? inLineup : players.slice(0, 5)
  const others = players.filter((p) => !board.includes(p))
  const maxProbability = Math.max(
    0.01,
    ...board.flatMap((p) => byPlayer.get(p.player_id)?.predictions.map((c) => c.probability) ?? []),
  )

  return (
    <div className="space-y-4">
      <header className="flex items-center gap-4">
        <TeamLogo name={team.name} side={side} large />
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-2xl font-bold tracking-tight">
            {team.name} <span className="font-normal text-ember-muted">{heading}</span>
          </h1>
          <p className="truncate text-sm text-ember-muted">
            {latest
              ? `Last series: ${plural(latest.games, 'game')} vs ${latest.opponent_name}, ${formatDate(latest.date)}`
              : ' '}
          </p>
        </div>
        <ModelQualityBadge />
      </header>

      <BurnedBar />

      {idleDays > STALE_DAYS && latest && (
        <p className="flex items-center gap-2.5 rounded-md border border-ember-warning/30 bg-ember-warning/10 px-4 py-2.5 text-sm">
          <TriangleAlert className="size-4 shrink-0 text-ember-warning" aria-hidden />
          No games since {formatDate(latest.date)}, so predictions lean on what others in each role play.
        </p>
      )}

      {predictions.isError && (
        <ErrorState title="Predictions could not be loaded" error={predictions.error} onRetry={() => predictions.refetch()} />
      )}

      {pools.isError ? (
        <ErrorState title="Champion pools could not be loaded" error={pools.error} onRetry={() => pools.refetch()} />
      ) : pools.isPending ? (
        <CardsSkeleton />
      ) : players.length === 0 ? (
        <EmptyState
          icon={CalendarX}
          title={`No ${team.name} games in the selected dates`}
          description="Widen the date window to see their champion pools."
          action={{ label: 'Use all games', onClick: () => setWindow({}) }}
        />
      ) : (
        <>
          <section aria-label="Players">
            <div className="grid grid-cols-5 items-start gap-3">
              {board.map((p, i) => (
                <PlayerCard
                  key={p.player_id}
                  index={i}
                  player={p}
                  prediction={byPlayer.get(p.player_id)}
                  latestSeries={latest}
                  burned={burned}
                  side={side}
                  maxProbability={maxProbability}
                />
              ))}
            </div>
            <Legend halfLife={predictions.data?.half_life_days} windowed={Boolean(dateFrom || dateTo)} />
          </section>
          <TeamTendencies teamId={team.team_id} window={window} side={side} />
          <OtherPlayers players={others} side={side} />
        </>
      )}
    </div>
  )
}

function Legend({ halfLife, windowed }: { halfLife: number | undefined; windowed: boolean }) {
  return (
    <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-ember-muted">
      <span className="flex items-center gap-1.5">
        <SignatureMark /> Signature: 5+ games, {percent(0.55)}+ won
      </span>
      <span className="flex items-center gap-1.5">
        <RecentBurnMark /> Recently burned: played in the last series
      </span>
      {halfLife && (
        <span>
          Predictions use {windowed ? 'all games, not just the selected dates' : 'all games'}; a game's weight halves
          every {halfLife} days
        </span>
      )}
    </div>
  )
}

function CardsSkeleton() {
  return (
    <div className="grid grid-cols-5 gap-3" role="status" aria-label="Loading players">
      {Array.from({ length: 5 }, (_, i) => (
        <PlayerCardSkeleton key={i} />
      ))}
    </div>
  )
}

function BoardSkeleton() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-14 w-96" />
      <Skeleton className="h-14" />
      <CardsSkeleton />
    </div>
  )
}
