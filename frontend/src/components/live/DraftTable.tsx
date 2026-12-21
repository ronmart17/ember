import { Bar } from '@/components/common/Bar'
import { ChampionIcon } from '@/components/common/ChampionIcon'
import { ChampionPicker } from '@/components/common/ChampionPicker'
import { SketchLines } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import { percent, plural } from '@/lib/format'
import type { PlayerPrediction, TeamKey } from '@/lib/types'
import { cn } from '@/lib/utils'
import { X } from 'lucide-react'
import type { ReactNode } from 'react'

const SUGGESTIONS = 4

interface DraftTableProps {
  team: TeamKey
  name: string
  players: PlayerPrediction[]
  draft: Record<string, string>
  /** Burned, or already entered for someone in this game */
  unavailable: string[]
  onPick?: (playerId: string, champion: string | null) => void
  /** Replaces the entry controls */
  children?: (player: PlayerPrediction) => ReactNode
}

/** One team's five, what they played, and how much of each pool is left. */
export function DraftTable({ team, name, players, draft, unavailable, onPick, children }: DraftTableProps) {
  if (players.length === 0) return <SketchLines rows={8} />

  const entry = (p: PlayerPrediction) => {
    const champion = draft[p.player_id]
    if (champion) {
      return (
        <span className="flex items-center gap-2">
          <ChampionIcon name={champion} size={28} />
          <span className="name text-lg">{champion}</span>
          <button
            type="button"
            aria-label={`Remove ${champion}`}
            className="p-1 text-soft hover:text-graphite"
            onClick={() => onPick?.(p.player_id, null)}
          >
            <X className="size-3.5" aria-hidden />
          </button>
        </span>
      )
    }
    return (
      <span className="flex items-center gap-1.5">
        {p.predictions
          .filter((c) => !unavailable.includes(c.champion))
          .slice(0, SUGGESTIONS)
          .map((c) => (
            <Tip key={c.champion} content={`${c.champion}, ${percent(c.probability)} chance`}>
              <button
                type="button"
                aria-label={`${p.player_name} played ${c.champion}`}
                onClick={() => onPick?.(p.player_id, c.champion)}
              >
                <ChampionIcon name={c.champion} size={28} />
              </button>
            </Tip>
          ))}
        <ChampionPicker exclude={unavailable} onSelect={(c) => onPick?.(p.player_id, c)}>
          <button
            type="button"
            aria-label={`Another champion for ${p.player_name}`}
            className="h-7 px-1.5 text-ballpoint underline underline-offset-2 hover:text-graphite"
          >
            Other
          </button>
        </ChampionPicker>
      </span>
    )
  }

  return (
    <table className="w-full table-fixed" aria-label={name}>
      <thead>
        <tr className="h-8 border-b-2 border-graphite">
          <th className={cn('name w-[27%] truncate text-base', team === 'our' ? 'text-ballpoint' : 'text-graphite')}>
            {name}
          </th>
          <th>Played</th>
          <th colSpan={2} className="w-[26%]">
            Pool left
          </th>
        </tr>
      </thead>
      <tbody>
        {players.map((p) => (
          <tr key={p.player_id} className="h-11 border-b border-rule">
            <td className="truncate pr-2 font-medium">{p.player_name}</td>
            <td className="whitespace-nowrap">{children ? children(p) : entry(p)}</td>
            <td>
              <Bar value={p.pool_left} kind="estimate" />
            </td>
            <td className="w-12 text-right font-medium">
              <Tip
                content={`${percent(p.pool_left, 1)} of what ${p.player_name} usually picks is not burned yet, from ${p.total_games} official games${p.scrims ? ` and ${plural(p.scrims, 'scrim')}` : ''}, with recent ones counting more`}
              >
                <span tabIndex={0}>{percent(p.pool_left)}</span>
              </Tip>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
