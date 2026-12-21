import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { TeamStamp } from '@/components/common/TeamStamp'
import { ScrimLedger } from '@/components/pool/ScrimLedger'
import { Button } from '@/components/ui/button'
import { SketchLines } from '@/components/ui/skeleton'
import { daysBetween, formatDate, percent, plural } from '@/lib/format'
import { useDataInfo, usePools, usePredictions, useTeams } from '@/lib/queries'
import { LOW_SAMPLE, type Side } from '@/lib/scouting'
import { useSeries } from '@/lib/series-context'
import type { TeamSummary } from '@/lib/types'
import { cn } from '@/lib/utils'
import { Printer } from 'lucide-react'
import { useEffect } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { BurnedBar } from './BurnedBar'
import { ModelQualityBadge } from './ModelQualityBadge'
import { OtherPlayers } from './OtherPlayers'
import { LastSeriesMark, SignatureMark } from './marks'
import { PlayerTable } from './PlayerTable'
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
  if (query.isPending) return <SketchLines rows={24} />
  if (!team) {
    return <EmptyState {...noTeam} action={{ label: 'Choose teams', onClick: () => navigate('/') }} />
  }
  return <Report key={team.team_id} {...props} team={team} />
}

function Report({ side, heading, team }: TeamReportProps & { team: TeamSummary }) {
  const { config, burned, setWindow } = useSeries()
  const { dateFrom, dateTo } = config
  const window = { dateFrom, dateTo }
  const pools = usePools(team.team_id, window)
  const predictions = usePredictions(team.team_id, burned, side === 'our')
  const { data: info } = useDataInfo()

  const latest = predictions.data?.latest_series
  const idleDays = latest && info ? daysBetween(latest.date, info.last_game) : 0
  const byPlayer = new Map(predictions.data?.players.map((p) => [p.player_id, p]))
  const players = pools.data?.players ?? []
  const inLineup = players.filter((p) => p.in_lineup)
  // Teams that lost their lineup (or a window that ends before it) still get a board
  const board = inLineup.length ? inLineup : players.slice(0, 5)
  const others = players.filter((p) => !board.includes(p))

  return (
    <div className="space-y-5">
      <header className="flex items-start gap-6 print:flex-wrap print:gap-y-1">
        <TeamStamp name={team.name} side={side} size="lg" />
        <div className="min-w-0 flex-1">
          <h1
            className={cn(
              'truncate text-[40px] leading-11 font-extrabold print:text-[28px] print:leading-8',
              side === 'our' && 'text-ballpoint print:text-graphite',
            )}
          >
            {team.name}
          </h1>
          <p className="mt-1">
            {heading}
            {latest && (
              <span className="text-soft">
                . Last series: {plural(latest.games, 'game')} vs {latest.opponent_name}, {formatDate(latest.date)}
              </span>
            )}
          </p>
          {info && (
            <p className="hidden text-soft print:block">
              {info.source === 'synthetic' ? 'Demo data, fictional teams' : 'Match data by GRID'}, up to{' '}
              {formatDate(info.last_game)}. Best of {config.bestOf}.
            </p>
          )}
        </div>
        <div className="flex flex-col items-end gap-2 print:basis-full print:items-start">
          <div className="flex gap-2">
            {side === 'our' && (
              <Button
                disabled={!players.length}
                onClick={() => document.getElementById('scrim-ledger')?.scrollIntoView()}
              >
                Add scrims
              </Button>
            )}
            <Button onClick={() => globalThis.print()} disabled={!players.length}>
              <Printer className="size-4" aria-hidden />
              Print scouting sheet
            </Button>
          </div>
          <ModelQualityBadge />
        </div>
      </header>

      <BurnedBar />

      {idleDays > STALE_DAYS && latest && (
        <p>
          <strong className="font-semibold">No games since {formatDate(latest.date)}.</strong> Predictions lean on what
          others in each role play.
        </p>
      )}

      {predictions.isError && (
        <ErrorState title="Predictions could not be loaded" error={predictions.error} onRetry={() => predictions.refetch()} />
      )}

      {pools.isError ? (
        <ErrorState title="Champion pools could not be loaded" error={pools.error} onRetry={() => pools.refetch()} />
      ) : pools.isPending ? (
        <SketchLines rows={24} />
      ) : players.length === 0 ? (
        <EmptyState
          title={`No ${team.name} games in the selected dates`}
          description="Widen the date window to see their champion pools."
          action={{ label: 'Use all games', onClick: () => setWindow({}) }}
        />
      ) : (
        <>
          <section aria-label="Players">
            <PlayerTable players={board} predictions={byPlayer} latestSeries={latest} burned={burned} />
            <Legend halfLife={predictions.data?.half_life_days} windowed={Boolean(dateFrom || dateTo)} />
          </section>
          <div className="space-y-10 pt-5">
            {side === 'our' && <ScrimLedger key={team.team_id} team={team} players={players} />}
            <TeamTendencies teamId={team.team_id} window={window} side={side} />
            <OtherPlayers players={others} />
          </div>
        </>
      )}
    </div>
  )
}

function Legend({ halfLife, windowed }: { halfLife: number | undefined; windowed: boolean }) {
  return (
    <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[13px] text-soft">
      <span className="flex items-center gap-1.5">
        <SignatureMark /> Signature: 5+ games, {percent(0.55)}+ won
      </span>
      <span className="flex items-center gap-1.5">
        <LastSeriesMark /> Played last series
      </span>
      <span className="flex items-center gap-1.5">
        <span aria-hidden className="hatch h-2.5 w-6" /> Estimate, relative to the player's top pick
      </span>
      <span className="flex items-center gap-1.5">
        <span aria-hidden className="hatch-low h-2.5 w-6" /> Low sample, under {LOW_SAMPLE} games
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
