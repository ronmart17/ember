import { Bar } from '@/components/common/Bar'
import { RoleName } from '@/components/scouting/marks'
import { Tip } from '@/components/ui/tooltip'
import { percent } from '@/lib/format'
import { tightestPool } from '@/lib/plan'
import type { PlayerPoolHealth, SimulateResponse, TeamKey } from '@/lib/types'
import { cn } from '@/lib/utils'

interface PoolHealthProps {
  plan: SimulateResponse
  /** The same series without the what-ifs, to show what they change */
  base: SimulateResponse | undefined
  bestOf: number
  names: Record<TeamKey, string>
}

/** How many comfort champions each player has left when each game starts. Columns line up with the game sheets. */
export function PoolHealth({ plan, base, bestOf, names }: PoolHealthProps) {
  const games = Array.from({ length: bestOf }, (_, i) => i + 1)
  // One scale for everyone, so a shallow pool looks shallow
  const deepest = Math.max(1, ...plan.pool_health.map((p) => p.comfort_total))
  const baseOf = new Map(base?.pool_health.map((p) => [p.player_id, p]))

  // Compared as shown: two cells that read the same cannot be told apart
  const fewest = (team: TeamKey) =>
    Math.min(
      ...plan.pool_health
        .filter((p) => p.team === team && p.comfort_total > 0)
        .flatMap((p) => p.games.map((g) => Math.round(g.comfort_left))),
    )
  const lowest = { our: fewest('our'), opponent: fewest('opponent') }

  const cell = (player: PlayerPoolHealth, game: number) => {
    const at = player.games.find((g) => g.game === game)
    if (!at) return null
    const before = baseOf.get(player.player_id)?.games.find((g) => g.game === game)
    const change = before ? Number((at.comfort_left - before.comfort_left).toFixed(1)) : 0
    const left = Math.round(at.comfort_left)
    const low = player.comfort_total > 0 && left === lowest[player.team]
    return (
      <Tip
        content={
          <>
            <p className="font-semibold">
              {player.player_name} enters game {game} with {at.comfort_left.toFixed(1)} of {player.comfort_total} comfort
              champions
            </p>
            <p>
              Average of {plan.n_sims.toLocaleString('en-US')} simulated series. At least 3 are left in{' '}
              {percent(at.at_least_3)} of them. By how often they are played, that is {percent(at.pool_left)} of the pool.
              {player.comfort_from_scrims > 0 && ` ${player.comfort_from_scrims} of the ${player.comfort_total} count thanks to scrims.`}
            </p>
            {change !== 0 && <p>Without the what-ifs it is {before!.comfort_left.toFixed(1)}.</p>}
          </>
        }
      >
        <div tabIndex={0} className="flex items-center gap-2">
          <Bar value={at.comfort_left / deepest} />
          <span className="shrink-0 text-right font-medium">
            <span className={cn('inline-block min-w-8 border px-1', low ? 'border-graphite bg-desk font-bold' : 'border-transparent')}>
              ≈{left}
              {low && <span className="sr-only">, the team's fewest</span>}
            </span>
            {change !== 0 && (
              <span className="ml-1 font-normal text-ballpoint">
                {change > 0 ? '+' : '−'}
                {Math.abs(change).toFixed(1)}
              </span>
            )}
          </span>
        </div>
      </Tip>
    )
  }

  return (
    <section aria-labelledby="health-heading" className="print:break-before-page">
      <h2 id="health-heading" className="text-2xl leading-8">
        Pool health
      </h2>
      <p className="text-soft">
        Expected comfort picks left when each game starts, if it is played: champions with 3 or more games
        {plan.scrims_used > 0 && ', scrims included,'} not burned yet. Bans are not counted. Each team's fewest is boxed.{base && ' Blue figures are the change from your what-ifs.'}
      </p>
      <table className="mt-2 w-full table-fixed">
        <colgroup>
          <col className="w-[128px]" />
        </colgroup>
        <thead>
          <tr className="h-8 border-b-2 border-graphite">
            <th>Player</th>
            {games.map((g) => (
              <th key={g} className="pl-6">
                Game {g}
              </th>
            ))}
          </tr>
        </thead>
        {(['our', 'opponent'] as const).map((team) => (
          <tbody key={team} className="border-b border-graphite">
            <tr>
              <th scope="rowgroup" colSpan={bestOf + 1} className="pt-2">
                <span className="flex items-baseline gap-6">
                  <span className={cn('name text-base', team === 'our' ? 'text-ballpoint' : 'text-graphite')}>{names[team]}</span>
                  <TightestNote plan={plan} team={team} />
                </span>
              </th>
            </tr>
            {plan.pool_health
              .filter((p) => p.team === team)
              .map((p) => (
                <tr key={p.player_id} className="h-7 border-t border-rule">
                  <td className="truncate">
                    <span className="font-medium">{p.player_name}</span>{' '}
                    <span className="text-[13px] text-soft">
                      <RoleName role={p.role} />
                    </span>
                  </td>
                  {games.map((g) => (
                    <td key={g} className="pl-6">
                      {cell(p, g)}
                    </td>
                  ))}
                </tr>
              ))}
          </tbody>
        ))}
      </table>
    </section>
  )
}

function TightestNote({ plan, team }: { plan: SimulateResponse; team: TeamKey }) {
  const tightest = tightestPool(plan, team)
  if (!tightest) return null
  const { note, player, end } = tightest
  return (
    <Tip
      content={`${end.comfort_left.toFixed(1)} of ${player.comfort_total} comfort champions left on average when game ${end.game} starts, the fewest in the team. At least 3 are left in ${percent(end.at_least_3)} of ${plan.n_sims.toLocaleString('en-US')} simulated series.`}
    >
      <span tabIndex={0} className="note inline-block font-normal">
        {note}
      </span>
    </Tip>
  )
}
