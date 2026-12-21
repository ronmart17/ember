import { ChampionPicker } from '@/components/common/ChampionPicker'
import { Segmented } from '@/components/common/Segmented'
import { Button } from '@/components/ui/button'
import { useChampions } from '@/lib/queries'
import { liveLocks, nextGame, SIDE_LABEL, sideOf } from '@/lib/series'
import { useSeries } from '@/lib/series-context'
import type { LockedAction, MapSide, PlayerPoolHealth, TeamKey } from '@/lib/types'
import { useState } from 'react'
import { PatchChanges } from './PatchChanges'

const SIDES = (['blue', 'red'] as const).map((value) => ({ value, label: SIDE_LABEL[value] }))
const MAX_BANS = 5

interface WhatIfProps {
  names: Record<TeamKey, string>
  players: PlayerPoolHealth[]
}

/** Drawer above the game sheets: change an assumption and the series is simulated again. */
export function WhatIf({ names, players }: WhatIfProps) {
  const { config, setSide } = useSeries()
  const games = Array.from({ length: config.bestOf }, (_, i) => i + 1).filter((g) => g >= nextGame(config))
  return (
    <section
      id="what-if"
      aria-label="What if"
      className="grid grid-cols-[1fr_auto_1fr] border-y border-graphite bg-sheet py-4 [&>*]:px-5 [&>*:first-child]:pl-0 [&>*:last-child]:pr-0 [&>*+*]:border-l [&>*+*]:border-rule-strong"
    >
      <LockForm games={games} names={names} players={players} />
      <div>
        <h2 className="text-lg leading-6">Map side</h2>
        <p className="text-[13px] text-soft">For {names.our}</p>
        <div className="mt-2 space-y-1.5">
          {games.map((g) => (
            <div key={g} className="flex items-center gap-3">
              <span className="w-14">Game {g}</span>
              <Segmented<MapSide>
                size="sm"
                label={`Side in game ${g}`}
                value={sideOf(config, g)}
                options={SIDES}
                onChange={(side) => setSide(g, side)}
              />
            </div>
          ))}
        </div>
      </div>
      <PatchChanges />
    </section>
  )
}

function LockForm({ games, names, players }: WhatIfProps & { games: number[] }) {
  const { config, burned, setLocks } = useSeries()
  const { neverPicked } = useChampions()
  const [chosenGame, setGame] = useState(games[0])
  const [team, setTeam] = useState<TeamKey>('our')
  const [action, setAction] = useState<'pick' | 'ban'>('pick')
  const [chosenPlayer, setPlayer] = useState('')

  const game = games.includes(chosenGame) ? chosenGame : games[0]
  const lineup = players.filter((p) => p.team === team)
  const playerId = lineup.some((p) => p.player_id === chosenPlayer) ? chosenPlayer : lineup[0]?.player_id
  const samePick = (l: LockedAction) => action === 'pick' && l.game === game && l.player_id === playerId
  // A new pick replaces the one this player already had in that game
  const locks = liveLocks(config).filter((l) => !samePick(l))
  const full = action === 'ban' && locks.filter((l) => l.game === game && l.team === team && l.action === 'ban').length >= MAX_BANS

  // Whatever Fearless or the draft would not allow next to the other what-ifs
  const impossible = locks
    .filter((l) =>
      l.game === game || (action === 'pick' ? l.action === 'pick' || l.game > game : l.action === 'pick' && l.game < game),
    )
    .map((l) => l.champion)

  return (
    <div>
      <h2 className="text-lg leading-6">Lock a pick or a ban</h2>
      <p className="text-[13px] text-soft">A locked pick is kept open until its game</p>
      <div className="mt-2 space-y-2">
        <Segmented size="sm" label="Game" value={game} options={games.map((g) => ({ value: g, label: `Game ${g}` }))} onChange={setGame} />
        <Segmented
          size="sm"
          label="Team"
          value={team}
          options={[
            { value: 'our', label: names.our },
            { value: 'opponent', label: names.opponent },
          ]}
          onChange={setTeam}
        />
        <div className="flex flex-wrap items-center gap-2">
          <Segmented
            size="sm"
            label="Action"
            value={action}
            options={[
              { value: 'pick', label: 'Picks' },
              { value: 'ban', label: 'Bans' },
            ]}
            onChange={setAction}
          />
          {action === 'pick' && (
            <select
              aria-label="Player"
              value={playerId}
              onChange={(e) => setPlayer(e.target.value)}
              className="h-7 rounded-sm border border-graphite bg-sheet px-1.5 text-[13px]"
            >
              {lineup.map((p) => (
                <option key={p.player_id} value={p.player_id}>
                  {p.player_name}
                </option>
              ))}
            </select>
          )}
          <ChampionPicker
            exclude={[...burned, ...neverPicked, ...impossible]}
            onSelect={(champion) =>
              setLocks([...locks, { game, team, action, champion, ...(action === 'pick' && { player_id: playerId }) }])
            }
          >
            <Button size="sm" variant="primary" disabled={full || !playerId}>
              Choose champion
            </Button>
          </ChampionPicker>
        </div>
        {full && <p className="text-[13px] text-soft">That team already has 5 bans locked in game {game}.</p>}
      </div>
    </div>
  )
}
