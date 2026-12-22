import { ChampionIcon } from '@/components/common/ChampionIcon'
import { CrossOut } from '@/components/common/CrossOut'
import { SketchLines } from '@/components/ui/skeleton'
import { Tip } from '@/components/ui/tooltip'
import { type PlayedGame, SIDE_LABEL } from '@/lib/series'
import type { GamePlan, LockedAction, MapSide, TeamKey } from '@/lib/types'
import { X } from 'lucide-react'
import { AsUsual, PlanItems } from './PlanItems'

interface GameSheetProps {
  game: number
  side: MapSide
  names: Record<TeamKey, string>
  played: PlayedGame | undefined
  plan: GamePlan | undefined
  /** What the plan gives up in this game, if anything */
  cost: string | null
  /** Which of our players the plan leaves alone in this game */
  others: string | null
  nSims: number | undefined
  locks: LockedAction[]
  playerName: (playerId: string) => string
  onUnlock: (lock: LockedAction) => void
}

/** One game of the series: what was played, or what to do in it. */
export function GameSheet({ game, side, names, played, plan, cost, others, nSims, locks, playerName, onUnlock }: GameSheetProps) {
  return (
    <section
      aria-label={`Game ${game}`}
      className="keep-together h-full border border-rule-strong bg-sheet px-3 pt-2 pb-1 shadow-[1px_1px_0_var(--color-rule-strong)]"
    >
      <header className="flex items-baseline justify-between border-b border-graphite pb-1">
        <h2 className="text-xl leading-7">Game {game}</h2>
        <span className="bg-desk px-1.5 text-[13px]">{SIDE_LABEL[side]}</span>
      </header>

      {locks.map((lock) => (
        <p key={`${lock.action}-${lock.champion}`} className="flex items-start gap-2 border-b border-rule py-1.5 text-[13px]">
          <ChampionIcon name={lock.champion} />
          <span className="flex-1">
            What if {lock.player_id ? playerName(lock.player_id) : names[lock.team]}{' '}
            {lock.action === 'pick' ? 'picks' : 'bans'} <strong>{lock.champion}</strong>
          </span>
          <button
            type="button"
            aria-label={`Remove what-if for ${lock.champion} in game ${game}`}
            className="p-0.5 text-soft hover:text-graphite"
            onClick={() => onUnlock(lock)}
          >
            <X className="size-3.5" aria-hidden />
          </button>
        </p>
      ))}

      {played ? (
        <>
          <p className="py-1.5 text-soft">Won by {names[played.winner]}</p>
          <ul>
            {played.picks.map((p) => (
              <li key={p.champion} className="flex h-7 items-center gap-2 border-t border-rule">
                <ChampionIcon name={p.champion} className="opacity-60 grayscale" />
                <CrossOut burned>{p.champion}</CrossOut>
              </li>
            ))}
          </ul>
        </>
      ) : plan ? (
        <>
          {cost && (
            <Tip
              content={`Share of our picks that are comfort champions, without and with the plan, in ${nSims?.toLocaleString('en-US')} simulated series.`}
            >
              <p tabIndex={0} className="note border-b border-rule py-2">
                {cost}
              </p>
            </Tip>
          )}
          <PlanItems items={plan.items} />
          <AsUsual text={others} />
        </>
      ) : (
        <SketchLines rows={12} />
      )}
    </section>
  )
}
