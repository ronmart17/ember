import { ChampionIcon } from '@/components/common/ChampionIcon'
import { Tip } from '@/components/ui/tooltip'
import { formatDate, percent, plural } from '@/lib/format'
import { COMFORT_GAMES, type Side } from '@/lib/scouting'
import type { PlayerPool } from '@/lib/types'
import { RoleBadge, RoleName } from './RoleBadge'

export function OtherPlayers({ players, side }: { players: PlayerPool[]; side: Side }) {
  if (players.length === 0) return null
  return (
    <section aria-labelledby="others-heading">
      <h2 id="others-heading" className="text-base font-semibold">
        Not in the latest lineup
      </h2>
      <p className="mt-0.5 mb-3 text-sm text-ember-muted">
        Substitutes and former players whose last recorded game was for this team
      </p>
      <ul className="grid grid-cols-2 gap-3">
        {players.map((p) => (
          <li
            key={p.player_id}
            className="flex items-center gap-3 rounded-md border border-ember-border bg-ember-surface px-3.5 py-2.5"
          >
            <RoleBadge role={p.role} side={side} />
            <div className="min-w-0 flex-1">
              <h3 className="truncate text-sm font-semibold">{p.player_name}</h3>
              <p className="truncate text-xs text-ember-muted">
                <RoleName role={p.role} />, {plural(p.total_games, 'game')}, {p.comfort_count} with {COMFORT_GAMES}+ games
              </p>
            </div>
            <div className="flex gap-1.5">
              {p.champions.slice(0, 5).map((c) => (
                <Tip
                  key={c.champion}
                  content={`${c.champion}: ${plural(c.games, 'game')}, ${percent(c.win_rate)} won, last ${formatDate(c.last_played)}`}
                >
                  <button type="button" aria-label={c.champion} className="rounded-sm">
                    <ChampionIcon name={c.champion} size={28} />
                  </button>
                </Tip>
              ))}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
