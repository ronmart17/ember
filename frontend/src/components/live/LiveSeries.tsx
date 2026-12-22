import { ChampionIcon } from '@/components/common/ChampionIcon'
import { CrossOut } from '@/components/common/CrossOut'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { PageStatus } from '@/components/common/PageStatus'
import { Segmented } from '@/components/common/Segmented'
import { TeamStamp } from '@/components/common/TeamStamp'
import { AsUsual, PlanItems } from '@/components/simulator/PlanItems'
import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { SketchLines } from '@/components/ui/skeleton'
import { plural } from '@/lib/format'
import { asUsual } from '@/lib/plan'
import { usePredictions, useTeams } from '@/lib/queries'
import { exampleDraft, isOver, nextGame, type PlayedPick, score, SIDE_LABEL, sideOf } from '@/lib/series'
import { useSeries, useSeriesPlan } from '@/lib/use-series'
import type { MapSide, PlayerPrediction, TeamKey, TeamSummary } from '@/lib/types'
import { useReducedMotion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BurnedBoard } from './BurnedBoard'
import { DraftTable } from './DraftTable'

const ROLES = ['top', 'jungle', 'mid', 'bot', 'support']
const FIRST_STROKE_MS = 200
const STROKE_MS = 120
const REST_MS = 700

const lineup = (players: PlayerPrediction[] = []) =>
  players.filter((p) => p.in_lineup).sort((a, b) => ROLES.indexOf(a.role) - ROLES.indexOf(b.role))

export function LiveSeries() {
  const { teams } = useSeries()
  const navigate = useNavigate()
  const query = useTeams()

  if (query.isPending || query.isError) return <PageStatus title="Live series" query={query} />
  if (!teams.our || !teams.opponent) {
    return (
      <EmptyState
        title="No series to follow yet"
        description="Choose both teams, then cross champions off here as each game ends."
        action={{ label: 'Choose teams', onClick: () => navigate('/') }}
      />
    )
  }
  return <Match key={`${teams.our.team_id}-${teams.opponent.team_id}`} our={teams.our} opponent={teams.opponent} />
}

function Match({ our, opponent }: Record<TeamKey, TeamSummary>) {
  const { config, burned, locks, setPlayed, setDraft, setSide, clearSeries } = useSeries()
  const reducedMotion = useReducedMotion()
  const [winner, setWinner] = useState<TeamKey | ''>('')
  /** Strokes drawn so far while the last game is being crossed off, or null */
  const [strokes, setStrokes] = useState<number | null>(null)
  const predictions = { our: usePredictions(our.team_id, burned, true), opponent: usePredictions(opponent.team_id, burned) }
  const plan = useSeriesPlan()

  const { played } = config
  const last = played.at(-1)
  const total = last?.picks.length ?? 0
  useEffect(() => {
    if (strokes === null) return
    const wait = strokes === 0 ? FIRST_STROKE_MS : strokes < total ? STROKE_MS : REST_MS
    const timer = setTimeout(() => setStrokes(strokes < total ? strokes + 1 : null), wait)
    return () => clearTimeout(timer)
  }, [strokes, total])

  const names = { our: our.name, opponent: opponent.name }
  const wins = score(config)
  const over = isOver(config)
  const game = nextGame(config)
  const crossing = strokes !== null && last !== undefined
  const lineups = { our: lineup(predictions.our.data?.players), opponent: lineup(predictions.opponent.data?.players) }
  const picks: PlayedPick[] = (['our', 'opponent'] as const).flatMap((team) =>
    lineups[team]
      .filter((p) => config.draft[p.player_id] && !burned.includes(config.draft[p.player_id]))
      .map((p) => ({ champion: config.draft[p.player_id], team, player_id: p.player_id, player_name: p.player_name })),
  )
  const missing = lineups.our.length + lineups.opponent.length - picks.length
  const taken = picks.map((p) => p.champion)
  const failed = [predictions.our, predictions.opponent].find((q) => q.isError)
  const nextPlan = plan.data?.games.find((g) => g.game === game)

  const loaded = lineups.our.length > 0 && lineups.opponent.length > 0
  const fillExample = () => {
    setDraft(exampleDraft([...lineups.our, ...lineups.opponent], burned))
    setWinner('our')
  }
  const finish = () => {
    if (!winner) return
    setPlayed([...played, { game, ourSide: sideOf(config, game), winner, picks }])
    setDraft({})
    setWinner('')
    setStrokes(reducedMotion ? null : 0)
  }
  const undo = () => {
    if (!last) return
    setStrokes(null)
    setPlayed(played.slice(0, -1))
    setSide(last.game, last.ourSide)
    setDraft(Object.fromEntries(last.picks.map((p) => [p.player_id, p.champion])))
    setWinner(last.winner)
  }

  return (
    <div className="space-y-5">
      <header className="grid grid-cols-[1fr_auto_1fr] items-start gap-6">
        <div>
          <h1 className="text-[40px] leading-11 font-extrabold">
            {crossing ? `Game ${last.game}` : over ? 'Series over' : `Game ${game}`}
          </h1>
          <p className="mt-1 text-soft">Best of {config.bestOf}. Kept on this computer only.</p>
        </div>
        <div role="group" aria-label="Score" className="flex items-center gap-8">
          {(['our', 'opponent'] as const).map((team) => (
            <div key={team} className="flex items-center gap-3">
              <TeamStamp name={names[team]} side={team} />
              <div>
                <p className={team === 'our' ? 'font-semibold text-ballpoint' : 'font-semibold'}>{names[team]}</p>
                <p className="name text-2xl leading-7">{plural(wins[team], 'win')}</p>
              </div>
            </div>
          ))}
        </div>
        <div className="flex items-center justify-end gap-1">
          {last && <Button onClick={undo}>Undo game {last.game}</Button>}
          {burned.length > 0 && <StartOver onConfirm={() => { setStrokes(null); setWinner(''); clearSeries() }} />}
        </div>
      </header>
      <p className="sr-only" role="status">
        {burned.length > 0 && `${plural(burned.length, 'champion')} burned`}
      </p>

      {failed ? (
        <ErrorState title="Lineups could not be loaded" error={failed.error} onRetry={() => failed.refetch()} />
      ) : crossing ? (
        <div className="grid grid-cols-2 gap-10">
          {(['our', 'opponent'] as const).map((team) => (
            <CrossingTable
              key={team}
              name={names[team]}
              team={team}
              picks={last.picks.filter((p) => p.team === team)}
              players={lineups[team]}
              // Strokes jump from one team to the other, lane by lane
              isCrossed={(lane) => strokes > lane * 2 + (team === 'our' ? 0 : 1)}
            />
          ))}
        </div>
      ) : over ? (
        <p className="border-t border-graphite pt-4 text-base">
          {wins.our === wins.opponent
            ? `${names.our} and ${names.opponent} finished level.`
            : `${wins.our > wins.opponent ? names.our : names.opponent} won ${Math.max(wins.our, wins.opponent)} to ${Math.min(wins.our, wins.opponent)}.`}{' '}
          {plural(burned.length, 'champion')} burned along the way.
        </p>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-10">
            {(['our', 'opponent'] as const).map((team) => (
              <DraftTable
                key={team}
                team={team}
                name={names[team]}
                players={lineups[team]}
                draft={config.draft}
                unavailable={[...burned, ...taken]}
                onPick={(playerId, champion) => {
                  const { [playerId]: _, ...rest } = config.draft
                  setDraft(champion ? { ...rest, [playerId]: champion } : rest)
                }}
              />
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-x-6 gap-y-3 border-y border-graphite py-3">
            <span className="flex items-center gap-2">
              Our side
              <Segmented<MapSide>
                size="sm"
                label="Our side"
                value={sideOf(config, game)}
                options={(['blue', 'red'] as const).map((value) => ({ value, label: SIDE_LABEL[value] }))}
                onChange={(side) => setSide(game, side)}
              />
            </span>
            <span className="flex items-center gap-2">
              Winner
              <Segmented<TeamKey | ''>
                size="sm"
                label="Winner"
                value={winner}
                options={(['our', 'opponent'] as const).map((value) => ({ value, label: names[value] }))}
                onChange={setWinner}
              />
            </span>
            <span className="ml-auto flex items-center gap-3">
              {config.example && played.length === 0 && (
                <Button disabled={!loaded} onClick={fillExample}>
                  Fill game {game} with an example
                </Button>
              )}
              <span className="text-soft">
                {missing > 0 ? `${plural(missing, 'champion')} left to enter` : !winner && 'Choose the winner'}
              </span>
              <Button variant="primary" disabled={missing > 0 || !lineups.our.length || !winner} onClick={finish}>
                Cross off game {game}
              </Button>
            </span>
          </div>
        </>
      )}

      {!over && !crossing && (
        <section aria-label={`Plan for game ${game}`}>
          <h2 className="text-2xl leading-8">Plan for game {game}</h2>
          {plan.isError ? (
            <ErrorState title="The plan could not be calculated" error={plan.error} onRetry={() => plan.refetch()} />
          ) : nextPlan && !plan.isPlaceholderData ? (
            <>
              <PlanItems
                items={nextPlan.items}
                className="mt-1 grid auto-cols-fr grid-flow-col gap-6 border-t border-graphite [&>li]:border-b-0"
              />
              <AsUsual text={asUsual(nextPlan.items, plan.data!.pool_health, locks.filter((l) => l.game === game))} />
            </>
          ) : (
            <SketchLines rows={3} />
          )}
        </section>
      )}

      <BurnedBoard games={crossing ? played.slice(0, -1) : played} extra={config.extraBurned} names={names} crossing={crossing} />
    </div>
  )
}

function CrossingTable({ team, name, picks, players, isCrossed }: {
  team: TeamKey
  name: string
  picks: PlayedPick[]
  players: PlayerPrediction[]
  isCrossed: (lane: number) => boolean
}) {
  return (
    <DraftTable team={team} name={name} players={players} draft={{}} unavailable={[]}>
      {(player) => {
        const lane = picks.findIndex((p) => p.player_id === player.player_id)
        return lane >= 0 && <BurningName champion={picks[lane].champion} burned={isCrossed(lane)} />
      }}
    </DraftTable>
  )
}

function BurningName({ champion, burned }: { champion: string; burned: boolean }) {
  return (
    <span className="flex items-center gap-3">
      <ChampionIcon
        name={champion}
        size={32}
        className={burned ? 'opacity-60 grayscale transition-[filter,opacity] delay-300 duration-300' : undefined}
      />
      <span className="name text-2xl leading-8">
        <CrossOut burned={burned}>{champion}</CrossOut>
      </span>
    </span>
  )
}

function StartOver({ onConfirm }: { onConfirm: () => void }) {
  const [open, setOpen] = useState(false)
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="link">Start over</Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-64 p-3">
        <p>This erases every game entered for this series. It cannot be undone.</p>
        <Button
          size="sm"
          className="mt-3"
          onClick={() => {
            setOpen(false)
            onConfirm()
          }}
        >
          Erase and start over
        </Button>
      </PopoverContent>
    </Popover>
  )
}
