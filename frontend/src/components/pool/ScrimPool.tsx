import { Bar } from '@/components/common/Bar'
import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Tip } from '@/components/ui/tooltip'
import { percent, plural } from '@/lib/format'
import type { PlayerPool, ScrimPoolRow } from '@/lib/types'

/** Official pool against scrim pool, for every champion with a scrim. */
export function ScrimPool({ rows, players }: { rows: ScrimPoolRow[]; players: PlayerPool[] }) {
  const most = Math.max(...rows.flatMap((r) => [r.official_games, r.scrim_games]))
  const order = players.map((p) => p.player_id)
  const ids = [...new Set(rows.map((r) => r.player_id))].sort((a, b) => order.indexOf(a) - order.indexOf(b))

  const record = (games: number, wins: number, where: string) => (
    <Tip content={games ? `${plural(games, 'game')} ${where}, ${wins} won (${percent(wins / games)})` : `No games ${where}`}>
      <span tabIndex={0} className="flex items-center gap-2">
        <span className="w-20">
          <Bar value={games / most} kind="count" side={where === 'in scrims' ? 'our' : 'opponent'} />
        </span>
        <span className="font-medium">{games}</span>
        {games > 0 && <span className="text-soft">{wins} won</span>}
      </span>
    </Tip>
  )

  return (
    <div>
      <h3 className="text-lg leading-6">On stage and in scrims</h3>
      <table className="mt-1 w-full table-fixed">
        <thead>
          <tr className="h-8 border-b-2 border-graphite">
            <th className="w-[11%]">Player</th>
            <th className="w-[14%]">Champion</th>
            <th className="w-[16%]">On stage</th>
            <th className="w-[16%]">In scrims</th>
            <th className="w-[8%] text-right">Comfort</th>
            <th className="w-[16%] text-right leading-5">
              Chance to pick,
              <br />
              without → with scrims
            </th>
            <th><span className="sr-only">Note</span></th>
          </tr>
        </thead>
        {ids.map((id) => (
          <tbody key={id} className="border-b border-graphite">
            {rows
              .filter((r) => r.player_id === id)
              .map((r, i) => (
                <tr key={r.champion} className="h-8 border-t border-rule">
                  <td className="truncate font-medium">{i === 0 && r.player_name}</td>
                  <td>
                    <span className="flex items-center gap-2">
                      <ChampionIcon name={r.champion} />
                      <span className="truncate">{r.champion}</span>
                    </span>
                  </td>
                  <td>{record(r.official_games, r.official_wins, 'on stage')}</td>
                  <td>{record(r.scrim_games, r.scrim_wins, 'in scrims')}</td>
                  <td className="text-right">
                    <Tip content={`Average of ${plural(r.scrim_games, 'scrim')}, from 1 to 5`}>
                      <span tabIndex={0}>{r.mean_comfort.toFixed(1)}</span>
                    </Tip>
                  </td>
                  <td className="text-right">
                    <Tip
                      content={`Before anything is burned: ${percent(r.official_probability, 1)} from official games, ${percent(r.probability, 1)} with your scrims. Not validated.`}
                    >
                      <span tabIndex={0}>
                        <span className="text-soft">{percent(r.official_probability)} →</span>{' '}
                        <strong>{percent(r.probability)}</strong>
                      </span>
                    </Tip>
                  </td>
                  <td className="pl-5">
                    {r.official_games === 0 ? (
                      <p className="note">Never shown on stage{r.comfort_from_scrims && ', ready in scrims'}</p>
                    ) : (
                      r.comfort_from_scrims && <p className="note">A comfort pick thanks to scrims</p>
                    )}
                  </td>
                </tr>
              ))}
          </tbody>
        ))}
      </table>
    </div>
  )
}
