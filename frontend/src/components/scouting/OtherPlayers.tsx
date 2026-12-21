import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Tip } from '@/components/ui/tooltip'
import { formatDate, percent, plural } from '@/lib/format'
import type { PlayerPool } from '@/lib/types'
import { RoleName } from './marks'

export function OtherPlayers({ players }: { players: PlayerPool[] }) {
  if (players.length === 0) return null
  return (
    <section aria-labelledby="others-heading" className="keep-together">
      <h2 id="others-heading" className="text-2xl leading-8">
        Not in the latest lineup
      </h2>
      <p className="text-soft">Substitutes and former players whose last recorded game was for this team</p>
      <table className="mt-3 w-full">
        <thead>
          <tr className="h-8 border-b border-graphite">
            <th className="w-[20%]">Player</th>
            <th className="w-[12%]">Role</th>
            <th className="w-[8%] text-right">Games</th>
            <th className="w-[12%] text-right">Comfort</th>
            <th className="pl-10">Most played</th>
          </tr>
        </thead>
        <tbody>
          {players.map((p) => (
            <tr key={p.player_id} className="h-8 border-b border-rule">
              <td className="font-semibold">{p.player_name}</td>
              <td>
                <RoleName role={p.role} />
              </td>
              <td className="text-right">{p.total_games}</td>
              <td className="text-right">
                {p.comfort_count} of {p.unique_champions}
              </td>
              <td className="pl-10">
                <span className="flex gap-5">
                  {p.champions.slice(0, 4).map((c) => (
                    <Tip
                      key={c.champion}
                      content={`${c.champion}: ${plural(c.games, 'game')}, ${percent(c.win_rate)} won, last ${formatDate(c.last_played)}`}
                    >
                      <span tabIndex={0} className="flex items-center gap-1.5 whitespace-nowrap">
                        <ChampionIcon name={c.champion} />
                        {c.champion} <span className="text-soft">{c.games}</span>
                      </span>
                    </Tip>
                  ))}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
